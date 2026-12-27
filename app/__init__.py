"""Application factory."""
from dotenv import load_dotenv
from flask import Flask, render_template
from werkzeug.middleware.proxy_fix import ProxyFix

from .config import load_config
from .extensions import csrf, db, login_manager


def create_app(overrides=None):
    load_dotenv()
    # Not /static: some hosts (e.g. Runflare) let their nginx take over that path.
    app = Flask(__name__, static_url_path="/assets")
    app.config.update(load_config())
    app.config.update(overrides or {})

    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        # Concurrent writers wait for the lock instead of failing immediately.
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {"connect_args": {"timeout": 30}})

    if app.config["SESSION_COOKIE_SECURE"]:  # production runs behind an HTTPS proxy
        app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "برای ادامه وارد حساب خود شوید."
    login_manager.login_message_category = "error"

    from .services import user_service

    login_manager.user_loader(user_service.load_session_user)

    from .controllers import admin, auth, events, organizer, seo

    for module in (auth, events, organizer, admin, seo):
        app.register_blueprint(module.bp)

    from . import cli, presentation

    cli.register(app)
    presentation.register(app)

    def error_page(error):
        return render_template("error.html", code=error.code), error.code

    for code in (400, 403, 404):
        app.register_error_handler(code, error_page)

    return app


def __getattr__(name):
    """Build `app.app` only when a host asks for it (`gunicorn app:app`)."""
    if name != "app":
        raise AttributeError(name)
    from .hosting import build

    globals()["app"] = build(create_app)
    return globals()["app"]
