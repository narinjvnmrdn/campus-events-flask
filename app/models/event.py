import enum

from ..extensions import db


class Category(str, enum.Enum):
    WORKSHOP = "workshop"
    SEMINAR = "seminar"
    COMPETITION = "competition"
    FIELD_TRIP = "field_trip"
    OTHER = "other"


class Event(db.Model):
    __tablename__ = "events"
    __table_args__ = (
        db.CheckConstraint("capacity > 0", name="ck_event_capacity"),
        db.CheckConstraint("end_time > start_time", name="ck_event_times"),
    )

    id = db.Column(db.Integer, primary_key=True)
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(
        db.Enum(Category, native_enum=False, create_constraint=True, length=20), nullable=False
    )
    # Naive local time of the university (APP_TIMEZONE).
    start_time = db.Column(db.DateTime, nullable=False, index=True)
    end_time = db.Column(db.DateTime, nullable=False)
    location = db.Column(db.String(150), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    is_cancelled = db.Column(db.Boolean, nullable=False, default=False)
    # Bumped to take a write lock on the row (see services/locking.py).
    lock_version = db.Column(db.Integer, nullable=False, default=0)

    organizer = db.relationship("User")
