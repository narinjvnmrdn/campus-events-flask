from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import Category, Role
from ..services import event_service, registration_service
from .access import role_required, run_service

bp = Blueprint("organizer", __name__, url_prefix="/organizer")


@bp.get("/events")
@role_required(Role.ORGANIZER)
def my_events():
    return render_template(
        "organizer/list.html", rows=event_service.list_for_organizer(current_user.id)
    )


@bp.route("/events/new", methods=["GET", "POST"])
@role_required(Role.ORGANIZER)
def create():
    if request.method == "POST" and run_service(
        lambda: event_service.create(current_user, event_service.parse(request.form)),
        "رویداد ساخته شد.",
    ):
        return redirect(url_for("organizer.my_events"))
    return render_template(
        "organizer/form.html", values=request.form, categories=Category, event=None
    )


@bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@role_required(Role.ORGANIZER)
def edit(event_id):
    found = {}
    run_service(lambda: found.update(event=event_service.get_owned(current_user, event_id)))
    event = found["event"]
    if request.method == "POST":
        if run_service(
            lambda: event_service.update(
                current_user, event_id, event_service.parse(request.form)
            ),
            "تغییرات ذخیره شد.",
        ):
            return redirect(url_for("organizer.my_events"))
        values = request.form
    else:
        values = {
            "title": event.title,
            "description": event.description,
            "category": event.category.value,
            "start_time": event.start_time.isoformat(timespec="minutes"),
            "end_time": event.end_time.isoformat(timespec="minutes"),
            "location": event.location,
            "capacity": event.capacity,
        }
    return render_template(
        "organizer/form.html", values=values, categories=Category, event=event
    )


@bp.post("/events/<int:event_id>/cancel")
@role_required(Role.ORGANIZER)
def cancel(event_id):
    run_service(lambda: event_service.cancel(current_user, event_id), "رویداد لغو شد.")
    return redirect(url_for("organizer.my_events"))


@bp.get("/events/<int:event_id>/participants")
@role_required(Role.ORGANIZER)
def participants(event_id):
    found = {}
    run_service(lambda: found.update(event=event_service.get_owned(current_user, event_id)))
    return render_template(
        "organizer/participants.html",
        event=found["event"],
        confirmed=registration_service.participants(event_id),
        waitlist=registration_service.waitlist(event_id),
    )
