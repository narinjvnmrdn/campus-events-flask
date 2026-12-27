from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..services import user_service
from .access import run_service

bp = Blueprint("auth", __name__)


def _safe_next(target):
    """Only allow redirects inside this site."""
    if not target or not target.startswith("/") or "\\" in target:
        return None
    parts = urlsplit(target)
    return None if parts.scheme or parts.netloc else target


@bp.route("/register", methods=["GET", "POST"])
def sign_up():
    if current_user.is_authenticated:
        return redirect(url_for("events.index"))
    if request.method == "POST":
        form = request.form
        if run_service(
            lambda: user_service.sign_up(
                form.get("full_name"), form.get("email"), form.get("password")
            ),
            "حساب ساخته شد. اکنون وارد شوید.",
        ):
            return redirect(url_for("auth.login"))
    return render_template("auth/register.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("events.index"))
    if request.method == "POST":
        user = user_service.authenticate(request.form.get("email"), request.form.get("password"))
        if user:
            login_user(user)
            return redirect(_safe_next(request.args.get("next")) or url_for("events.index"))
        flash("ایمیل یا گذرواژه نادرست است.", "error")
    return render_template("auth/login.html")


@bp.post("/logout")
@login_required
def logout():
    logout_user()
    flash("از حساب خارج شدید.", "success")
    return redirect(url_for("events.index"))
