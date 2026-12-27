"""Authentication and user administration."""
import re

from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Event, Registration, Role, User
from . import clock, registration_service
from .errors import BusinessRuleError, PermissionDenied, ValidationError
from .locking import lock, transaction

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


def load_session_user(user_id):
    user = db.session.get(User, int(user_id))
    return user if user and user.active else None


def sign_up(full_name, email, password, role=Role.STUDENT):
    """Public sign-up uses the default role; other roles are for seeding only."""
    full_name = (full_name or "").strip()
    email = (email or "").strip().lower()
    password = password or ""
    if not full_name or len(full_name) > 100:
        raise ValidationError("نام را وارد کنید (حداکثر ۱۰۰ نویسه).")
    if not EMAIL_PATTERN.match(email) or len(email) > 255:
        raise ValidationError("ایمیل معتبر وارد کنید.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError("گذرواژه باید حداقل ۸ نویسه باشد.")
    user = User(full_name=full_name, email=email, role=role)
    user.set_password(password)
    try:
        with transaction():
            db.session.add(user)
    except IntegrityError:
        raise ValidationError("این ایمیل قبلاً ثبت شده است.") from None
    return user


def authenticate(email, password):
    user = find_by_email((email or "").strip().lower())
    if user and user.active and user.check_password(password or ""):
        return user
    return None


def find_by_email(email):
    return db.session.scalar(db.select(User).filter_by(email=email))


def list_users():
    return db.session.scalars(db.select(User).order_by(User.id)).all()


def change_role(admin, user_id, role_value):
    try:
        role = Role(role_value)
    except ValueError:
        raise ValidationError("نقش نامعتبر است.") from None
    _guard_admin_action(admin, user_id)
    with transaction():
        user = lock(User, user_id)
        if user.role == role:
            return
        _release_duties(user)
        user.role = role


def set_active(admin, user_id, active):
    _guard_admin_action(admin, user_id)
    with transaction():
        user = lock(User, user_id)
        if not active:
            _release_duties(user)
        user.active = active


def _guard_admin_action(admin, user_id):
    if admin.role != Role.ADMIN:
        raise PermissionDenied("فقط مدیر سامانه مجاز است.")
    if admin.id == user_id:
        raise BusinessRuleError("نمی‌توانید نقش یا وضعیت حساب خودتان را تغییر دهید.")


def _release_duties(user):
    """Run before a user loses their current role or gets disabled."""
    now = clock.now()
    if user.role == Role.ORGANIZER:
        active_events = db.session.scalar(
            db.select(db.func.count(Event.id)).where(
                Event.organizer_id == user.id,
                Event.is_cancelled.is_(False),
                Event.end_time > now,
            )
        )
        if active_events:
            raise BusinessRuleError("این برگزارکننده رویداد فعال دارد؛ ابتدا باید لغو شوند.")
    if user.role == Role.STUDENT:
        # Free the seats held in future events so the waiting list moves up.
        event_ids = db.session.scalars(
            db.select(Event.id)
            .join(Registration)
            .where(
                Registration.student_id == user.id,
                Event.is_cancelled.is_(False),
                Event.start_time > now,
            )
            .order_by(Event.id)
        ).all()
        for event_id in event_ids:
            event = lock(Event, event_id)
            registration = registration_service.find(user.id, event_id)
            if registration:
                registration_service.remove_and_promote(registration, event)
