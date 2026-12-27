from flask import Blueprint, redirect, render_template, request, url_for
from flask_login import current_user

from ..models import Role
from ..services import event_service, user_service
from .access import role_required, run_service

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("/")
@role_required(Role.ADMIN)
def dashboard():
    return render_template(
        "admin/dashboard.html",
        users=user_service.list_users(),
        events=event_service.list_all(),
    )


@bp.post("/users/<int:user_id>/role")
@role_required(Role.ADMIN)
def change_role(user_id):
    role = request.form.get("role")
    run_service(
        lambda: user_service.change_role(current_user, user_id, role), "نقش کاربر تغییر کرد."
    )
    return redirect(url_for("admin.dashboard"))


@bp.post("/users/<int:user_id>/active")
@role_required(Role.ADMIN)
def set_active(user_id):
    active = request.form.get("active") == "1"
    run_service(
        lambda: user_service.set_active(current_user, user_id, active), "وضعیت حساب تغییر کرد."
    )
    return redirect(url_for("admin.dashboard"))
