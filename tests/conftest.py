import os
from datetime import timedelta

import pytest
from flask import g

from app import create_app
from app.config import normalize_database_url
from app.extensions import db
from app.models import Category, Role
from app.services import clock, event_service, user_service

PASSWORD = "Test12345!"


@pytest.fixture
def app(tmp_path):
    # A file database (not :memory:) so that concurrent threads share it.
    # Set TEST_DATABASE_URL to a throw-away PostgreSQL database to test there.
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test",
            "WTF_CSRF_ENABLED": False,
            "SQLALCHEMY_DATABASE_URI": normalize_database_url(url),
        }
    )
    # Requests reuse the app context pushed below, so drop the user that
    # Flask-Login cached on it during the previous request.
    app.before_request(lambda: g.pop("_login_user", None) and None)
    with app.app_context():
        db.drop_all()
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def make_user(app):
    counter = {"n": 0}

    def factory(role=Role.STUDENT):
        counter["n"] += 1
        n = counter["n"]
        return user_service.sign_up(f"User {n}", f"u{n}@example.com", PASSWORD, role)

    return factory


@pytest.fixture
def organizer(make_user):
    return make_user(Role.ORGANIZER)


@pytest.fixture
def make_event(organizer):
    def factory(capacity=2, owner=None, title="Python Workshop", category=Category.WORKSHOP):
        start = clock.now() + timedelta(days=3)
        data = event_service.EventData(
            title=title,
            description="description",
            category=category,
            start_time=start,
            end_time=start + timedelta(hours=2),
            location="Room 1",
            capacity=capacity,
        )
        return event_service.create(owner or organizer, data)

    return factory


@pytest.fixture
def travel(monkeypatch):
    """Move the application clock into the future."""
    real_now = clock.now

    def move(**delta):
        monkeypatch.setattr(clock, "now", lambda: real_now() + timedelta(**delta))

    return move


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def login(app):
    """Return a new test client logged in as the given user."""

    def factory(user):
        browser = app.test_client()
        response = browser.post("/login", data={"email": user.email, "password": PASSWORD})
        assert response.status_code == 302
        return browser

    return factory
