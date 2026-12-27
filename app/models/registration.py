import enum

from ..extensions import db


class RegistrationStatus(str, enum.Enum):
    CONFIRMED = "confirmed"
    WAITLISTED = "waitlisted"


class Registration(db.Model):
    __tablename__ = "registrations"
    __table_args__ = (
        # R4 is also guaranteed by the database itself.
        db.UniqueConstraint("event_id", "student_id", name="uq_registration_event_student"),
        # Ids are never reused, so id order is the waiting-list order.
        {"sqlite_autoincrement": True},
    )

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    status = db.Column(
        db.Enum(RegistrationStatus, native_enum=False, create_constraint=True, length=20),
        nullable=False,
    )
    created_at = db.Column(db.DateTime, nullable=False)

    event = db.relationship("Event")
    student = db.relationship("User")
