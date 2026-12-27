"""Application factory."""
from dotenv import load_dotenv
from flask import Flask, render_template

from .config import load_config
from .extensions import csrf, db, login_manager


def create_app(overrides=None):
    load_dotenv()
    app = Flask(__name__)
    app.config.update(load_config())
    app.config.update(overrides or {})

    if app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        # Concurrent writers wait for the lock instead of failing immediately.
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {"connect_args": {"timeout": 30}})

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "برای ادامه وارد حساب خود شوید."
    login_manager.login_message_category = "error"

    from .services import user_service

    login_manager.user_loader(user_service.load_session_user)

    from .controllers import admin, auth, events, organizer

    for module in (auth, events, organizer, admin):
        app.register_blueprint(module.bp)

    from . import cli, presentation

    cli.register(app)
    presentation.register(app)

    def error_page(error):
        return render_template("error.html", code=error.code), error.code

    for code in (400, 403, 404):
        app.register_error_handler(code, error_page)

    return app
