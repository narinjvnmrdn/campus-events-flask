"""Public event pages and student actions."""
from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import Category, Role
from ..services import event_service, registration_service
from ..services.errors import NotFound
from .access import role_required, run_service

bp = Blueprint("events", __name__)


@bp.get("/")
def index():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    return render_template(
        "events/list.html",
        events=event_service.list_upcoming(query, category),
        categories=Category,
        query=query,
        selected=category,
    )


@bp.get("/events/<int:event_id>")
def detail(event_id):
    try:
        event = event_service.get_visible(event_id, current_user)
    except NotFound:
        abort(404)
    registration = None
    if current_user.is_authenticated and current_user.role == Role.STUDENT:
        registration = registration_service.find(current_user.id, event.id)
    return render_template(
        "events/detail.html",
        event=event,
        registration=registration,
        position=registration_service.waitlist_position(registration),
        remaining=event_service.remaining_seats(event),
        started=event_service.has_started(event),
    )


@bp.post("/events/<int:event_id>/register")
@role_required(Role.STUDENT)
def register(event_id):
    student_id = current_user.id
    run_service(
        lambda: registration_service.register(student_id, event_id),
        "درخواست ثبت‌نام شما ثبت شد؛ وضعیت را ببینید.",
    )
    return redirect(url_for("events.detail", event_id=event_id))


@bp.post("/events/<int:event_id>/cancel-registration")
@role_required(Role.STUDENT)
def cancel_registration(event_id):
    student_id = current_user.id
    run_service(
        lambda: registration_service.cancel(student_id, event_id), "ثبت‌نام شما لغو شد."
    )
    return redirect(url_for("events.detail", event_id=event_id))


@bp.get("/my-events")
@role_required(Role.STUDENT)
def my_events():
    return render_template(
        "events/my_events.html", rows=registration_service.for_student(current_user.id)
    )
