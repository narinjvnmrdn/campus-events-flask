"""At least one test for each business rule R1-R7."""
from dataclasses import replace
from datetime import timedelta

import pytest

from app.extensions import db
from app.models import Event, RegistrationStatus
from app.services import event_service
from app.services import registration_service as registrations
from app.services.errors import BusinessRuleError

CONFIRMED = RegistrationStatus.CONFIRMED
WAITLISTED = RegistrationStatus.WAITLISTED


def status(student, event):
    db.session.expire_all()
    row = registrations.find(student.id, event.id)
    return row.status if row else None


def data_of(event, **changes):
    fields = event_service.EventData.__dataclass_fields__
    data = event_service.EventData(**{name: getattr(event, name) for name in fields})
    return replace(data, **changes)


def sign_all(students, event):
    for student in students:
        registrations.register(student.id, event.id)


def test_r1_confirmed_never_exceeds_capacity(make_user, make_event):
    event = make_event(capacity=2)
    sign_all([make_user() for _ in range(5)], event)
    assert registrations.confirmed_count(event.id) == 2


def test_r2_full_event_adds_to_end_of_waiting_list(make_user, make_event):
    event = make_event(capacity=1)
    a, b, c = (make_user() for _ in range(3))
    sign_all([a, b, c], event)
    assert [r.student_id for r in registrations.waitlist(event.id)] == [b.id, c.id]
    assert registrations.waitlist_position(registrations.find(c.id, event.id)) == 2


def test_r3_cancelling_confirmed_promotes_first_waitlisted(make_user, make_event):
    event = make_event(capacity=1)
    a, b, c = (make_user() for _ in range(3))
    sign_all([a, b, c], event)
    registrations.cancel(a.id, event.id)
    assert status(a, event) is None
    assert status(b, event) == CONFIRMED
    assert status(c, event) == WAITLISTED
    assert registrations.waitlist_position(registrations.find(c.id, event.id)) == 1


def test_r3_cancelling_waitlisted_promotes_nobody(make_user, make_event):
    event = make_event(capacity=1)
    a, b, c = (make_user() for _ in range(3))
    sign_all([a, b, c], event)
    registrations.cancel(b.id, event.id)
    assert status(a, event) == CONFIRMED
    assert status(c, event) == WAITLISTED


def test_r3_re_registering_goes_to_the_back(make_user, make_event):
    event = make_event(capacity=1)
    a, b, c = (make_user() for _ in range(3))
    sign_all([a, b, c], event)
    registrations.cancel(b.id, event.id)
    registrations.register(b.id, event.id)
    assert [r.student_id for r in registrations.waitlist(event.id)] == [c.id, b.id]


def test_increasing_capacity_promotes_in_order(organizer, make_user, make_event):
    event = make_event(capacity=1)
    a, b, c = (make_user() for _ in range(3))
    sign_all([a, b, c], event)
    event_service.update(organizer, event.id, data_of(event, capacity=2))
    assert status(b, event) == CONFIRMED
    assert status(c, event) == WAITLISTED


@pytest.mark.parametrize("capacity", [1, 5])
def test_r4_no_duplicate_registration(make_user, make_event, capacity):
    event = make_event(capacity=capacity)
    other, student = make_user(), make_user()
    sign_all([other, student], event)  # student is waitlisted when capacity is 1
    with pytest.raises(BusinessRuleError):
        registrations.register(student.id, event.id)
    total = len(registrations.participants(event.id)) + len(registrations.waitlist(event.id))
    assert total == 2


@pytest.mark.parametrize("action", [registrations.register, registrations.cancel])
def test_r5_started_event_is_closed(make_user, make_event, travel, action):
    event = make_event()
    student, other = make_user(), make_user()
    registrations.register(student.id, event.id)
    travel(days=3, minutes=1)
    target = other if action is registrations.register else student
    with pytest.raises(BusinessRuleError):
        action(target.id, event.id)
    assert registrations.confirmed_count(event.id) == 1


def test_r5_started_event_cannot_be_rescheduled(organizer, make_event, travel):
    event = make_event()
    data = data_of(event)
    travel(days=3, minutes=1)
    later = replace(data, start_time=data.start_time + timedelta(days=30),
                    end_time=data.end_time + timedelta(days=30))
    with pytest.raises(BusinessRuleError):
        event_service.update(organizer, event.id, later)


def test_r6_capacity_cannot_drop_below_confirmed(organizer, make_user, make_event):
    event = make_event(capacity=3)
    sign_all([make_user(), make_user()], event)
    with pytest.raises(BusinessRuleError):
        event_service.update(organizer, event.id, data_of(event, capacity=1))
    assert db.session.get(Event, event.id).capacity == 3
    event_service.update(organizer, event.id, data_of(event, capacity=2))  # equal is allowed
    assert db.session.get(Event, event.id).capacity == 2


def test_r7_cancelled_event_hidden_publicly_but_kept_for_student(
    organizer, make_user, make_event, login, client
):
    event = make_event(title="Secret Seminar")
    student = make_user()
    registrations.register(student.id, event.id)
    event_service.cancel(organizer, event.id)

    assert event_service.list_upcoming() == []
    assert b"Secret Seminar" not in client.get("/").data
    assert client.get(f"/events/{event.id}").status_code == 404

    page = login(student).get("/my-events").get_data(as_text=True)
    assert "Secret Seminar" in page and "لغوشده" in page
    with pytest.raises(BusinessRuleError):
        registrations.register(make_user().id, event.id)
