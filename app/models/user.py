import enum

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db


class Role(str, enum.Enum):
    STUDENT = "student"
    ORGANIZER = "organizer"
    ADMIN = "admin"


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    # A single column: every user has exactly one role.
    role = db.Column(
        db.Enum(Role, native_enum=False, create_constraint=True, length=20),
        nullable=False,
        default=Role.STUDENT,
    )
    active = db.Column(db.Boolean, nullable=False, default=True)
    lock_version = db.Column(db.Integer, nullable=False, default=0)

    @property
    def is_active(self):
        return self.active

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
