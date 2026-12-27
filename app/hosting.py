"""Entry point for hosts that start the project as `gunicorn app:app` (e.g. Runflare).

Those hosts give no chance to run commands first, so this prepares the secret
key, the tables and the demo data on first start.
"""
import os
import secrets
from contextlib import contextmanager
from pathlib import Path

from werkzeug.middleware.proxy_fix import ProxyFix

from .cli import seed_demo_data
from .extensions import db

INSTANCE = Path(__file__).resolve().parent.parent / "instance"


@contextmanager
def only_one_worker():
    """Workers start together; let one of them initialise at a time."""
    INSTANCE.mkdir(exist_ok=True)
    with open(INSTANCE / "init.lock", "w") as handle:
        try:
            import fcntl  # not available on Windows

            fcntl.flock(handle, fcntl.LOCK_EX)
        except ImportError:
            pass
        yield


def stored_secret_key():
    """A random key kept on the server, used when SECRET_KEY is not set."""
    path = INSTANCE / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text()


def build(create_app):
    with only_one_worker():
        overrides = {}
        if not os.environ.get("SECRET_KEY"):
            overrides["SECRET_KEY"] = stored_secret_key()
        app = create_app(overrides)
        with app.app_context():
            db.create_all()
            seed_demo_data()
            db.session.remove()
            db.engine.dispose()
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1)
    return app
