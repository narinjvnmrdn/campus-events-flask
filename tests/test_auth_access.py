"""Login/logout, role-based access, ownership and the admin panel."""
import pytest

from app import create_app
from app.extensions import db
from app.models import Category, Role, User
from app.services import event_service, registration_service
from app.services.errors import BusinessRuleError

from .conftest import PASSWORD


def test_sign_up_login_logout(client):
    form = {"full_name": "Sara", "email": "Sara@Example.com", "password": PASSWORD}
    assert client.post("/register", data=form | {"role": "admin"}).status_code == 302
    user = db.session.scalar(db.select(User).filter_by(email="sara@example.com"))
    assert user.role == Role.STUDENT  # the role field from the client is ignored
    assert user.password_hash != PASSWORD

    client.post("/login", data={"email": "sara@example.com", "password": PASSWORD})
    assert client.get("/my-events").status_code == 200
    assert client.post("/logout").status_code == 302
    assert client.get("/my-events").status_code == 302


def test_wrong_password_is_rejected(client, make_user):
    user = make_user()
    client.post("/login", data={"email": user.email, "password": "wrong-password"})
    assert client.get("/my-events").status_code == 302


def test_login_does_not_redirect_to_other_sites(client, make_user):
    user = make_user()
    response = client.post(
        "/login?next=//evil.example", data={"email": user.email, "password": PASSWORD}
    )
    assert response.headers["Location"] == "/"


ALLOWED = {
    "/my-events": Role.STUDENT,
    "/organizer/events": Role.ORGANIZER,
    "/organizer/events/new": Role.ORGANIZER,
    "/admin/": Role.ADMIN,
}


@pytest.mark.parametrize("path", ALLOWED)
@pytest.mark.parametrize("role", list(Role))
def test_pages_are_restricted_by_role(make_user, login, path, role):
    response = login(make_user(role)).get(path)
    assert response.status_code == (200 if ALLOWED[path] == role else 403)


@pytest.mark.parametrize("path", ALLOWED)
def test_anonymous_users_are_sent_to_login(client, path):
    response = client.get(path)
    assert response.status_code == 302 and "/login" in response.headers["Location"]


@pytest.mark.parametrize("role", [Role.ORGANIZER, Role.ADMIN])
def test_only_students_can_register(make_user, make_event, login, role):
    event = make_event()
    assert login(make_user(role)).post(f"/events/{event.id}/register").status_code == 403


def test_organizer_cannot_touch_another_organizers_event(make_user, make_event, login):
    event = make_event(title="Original")
    intruder = login(make_user(Role.ORGANIZER))
    base = f"/organizer/events/{event.id}"
    assert intruder.get(f"{base}/edit").status_code == 403
    assert intruder.post(f"{base}/edit", data={"title": "Hacked"}).status_code == 403
    assert intruder.post(f"{base}/cancel").status_code == 403
    assert intruder.get(f"{base}/participants").status_code == 403
    db.session.expire_all()
    assert event.title == "Original" and not event.is_cancelled


def test_organizer_creates_edits_and_sees_lists(organizer, make_user, login):
    browser = login(organizer)
    form = {
        "title": "New Event", "description": "d", "category": "seminar",
        "start_time": "2099-01-01T10:00", "end_time": "2099-01-01T12:00",
        "location": "Hall", "capacity": "1",
    }
    assert browser.post("/organizer/events/new", data=form).status_code == 302
    [(event, _, _)] = event_service.list_for_organizer(organizer.id)
    assert browser.post(f"/organizer/events/{event.id}/edit",
                        data=form | {"title": "Renamed"}).status_code == 302
    students = [make_user(), make_user()]
    for student in students:
        registration_service.register(student.id, event.id)
    page = browser.get(f"/organizer/events/{event.id}/participants").get_data(as_text=True)
    assert page.index(students[0].email) < page.index(students[1].email)
    assert "Renamed" in page


def test_invalid_event_form_is_not_saved(organizer, login):
    response = login(organizer).post("/organizer/events/new", data={"title": "x"})
    assert response.status_code == 200
    assert event_service.list_for_organizer(organizer.id) == []


def test_search_and_category_filter(make_event):
    make_event(title="Python Workshop")
    make_event(title="AI Seminar", category=Category.SEMINAR)
    titles = lambda **kw: [e.title for e, _ in event_service.list_upcoming(**kw)]
    assert titles(query="python") == ["Python Workshop"]
    assert titles(category="seminar") == ["AI Seminar"]
    assert titles(query="%") == []


def test_admin_grants_organizer_role(make_user, login):
    admin, student = make_user(Role.ADMIN), make_user()
    response = login(admin).post(f"/admin/users/{student.id}/role", data={"role": "organizer"})
    assert response.status_code == 302
    db.session.expire_all()
    assert student.role == Role.ORGANIZER


def test_non_admin_cannot_change_roles(make_user, login):
    student = make_user()
    response = login(student).post(f"/admin/users/{student.id}/role", data={"role": "admin"})
    assert response.status_code == 403


def test_disabling_a_student_frees_the_seat(make_user, make_event, login):
    admin, first, second = make_user(Role.ADMIN), make_user(), make_user()
    event = make_event(capacity=1)
    registration_service.register(first.id, event.id)
    registration_service.register(second.id, event.id)
    browser = login(first)
    response = login(admin).post(f"/admin/users/{first.id}/active", data={"active": "0"})
    assert response.status_code == 302
    db.session.expire_all()
    assert [r.student_id for r in registration_service.participants(event.id)] == [second.id]
    assert browser.get("/my-events").status_code == 302  # existing session stops working


def test_organizer_with_active_events_keeps_role(make_user, organizer, make_event, login):
    from app.services import user_service

    admin = make_user(Role.ADMIN)
    make_event()
    with pytest.raises(BusinessRuleError):
        user_service.change_role(admin, organizer.id, "student")


def test_csrf_protection_is_active(tmp_path):
    app = create_app({"SECRET_KEY": "x", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/c.db"})
    response = app.test_client().post("/login", data={"email": "a@b.co", "password": "x"})
    assert response.status_code == 400


def test_search_engines_see_only_public_pages(client, organizer, make_event):
    visible, cancelled = make_event(), make_event()
    event_service.cancel(organizer, cancelled.id)
    sitemap = client.get("/sitemap.xml").get_data(as_text=True)
    assert f"/events/{visible.id}<" in sitemap
    assert f"/events/{cancelled.id}<" not in sitemap
    assert "Sitemap:" in client.get("/robots.txt").get_data(as_text=True)
