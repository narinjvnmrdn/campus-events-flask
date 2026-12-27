"""`flask init-db` and `flask seed`."""
from datetime import timedelta

from .extensions import db
from .models import Category, Role
from .services import clock, event_service, registration_service, user_service

# Public demo accounts listed in README.md (not sensitive).
DEMO_PASSWORD = "Demo12345!"
DEMO_USERS = [
    ("مدیر سامانه", "admin@example.com", Role.ADMIN),
    ("برگزارکننده اول", "organizer@example.com", Role.ORGANIZER),
    ("برگزارکننده دوم", "organizer2@example.com", Role.ORGANIZER),
    ("سارا محمدی", "student@example.com", Role.STUDENT),
    ("علی رضایی", "student2@example.com", Role.STUDENT),
    ("مریم احمدی", "student3@example.com", Role.STUDENT),
]


def seed_demo_data():
    """Idempotent: does nothing if the demo data already exists."""
    if user_service.find_by_email(DEMO_USERS[0][1]):
        return False
    users = {
        email: user_service.sign_up(name, email, DEMO_PASSWORD, role)
        for name, email, role in DEMO_USERS
    }
    base = clock.now().replace(hour=10, minute=0, second=0, microsecond=0)
    samples = [
        ("organizer@example.com", "کارگاه Git و GitHub", Category.WORKSHOP, 30, 2, "سایت کامپیوتر ۱"),
        ("organizer@example.com", "سمینار هوش مصنوعی", Category.SEMINAR, 45, 100, "آمفی‌تئاتر"),
        ("organizer@example.com", "مسابقه برنامه‌نویسی", Category.COMPETITION, 60, 30, "سالن مرکزی"),
        ("organizer2@example.com", "بازدید از مرکز داده", Category.FIELD_TRIP, 75, 15, "درب اصلی دانشگاه"),
    ]
    events = []
    for email, title, category, days, capacity, location in samples:
        start = base + timedelta(days=days)
        data = event_service.EventData(
            title=title,
            description=f"رویداد نمونه: {title}",
            category=category,
            start_time=start,
            end_time=start + timedelta(hours=2),
            location=location,
            capacity=capacity,
        )
        events.append(event_service.create(users[email], data))
    # The first event is full, with one student on the waiting list.
    first_event_id = events[0].id
    for email in ("student@example.com", "student2@example.com", "student3@example.com"):
        registration_service.register(users[email].id, first_event_id)
    return True


def register(app):
    @app.cli.command("init-db")
    def init_db():
        """Create the database tables (safe to run repeatedly)."""
        db.create_all()
        print("Database is ready.")

    @app.cli.command("seed")
    def seed():
        """Insert demo accounts and events."""
        print("Demo data added." if seed_demo_data() else "Demo data already present.")
