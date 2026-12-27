"""Event business rules: ownership, R6 and R7."""
from dataclasses import dataclass
from datetime import datetime

from ..extensions import db
from ..models import Category, Event, Registration, RegistrationStatus, Role
from . import clock, registration_service
from .errors import BusinessRuleError, NotFound, PermissionDenied, ValidationError
from .locking import lock, transaction

MAX_CAPACITY = 100_000


@dataclass(frozen=True)
class EventData:
    title: str
    description: str
    category: Category
    start_time: datetime
    end_time: datetime
    location: str
    capacity: int


def parse(form):
    """Turn raw form strings into validated EventData."""
    text = {}
    for name, label, limit in (
        ("title", "عنوان", 150),
        ("description", "توضیحات", 5000),
        ("location", "مکان", 150),
    ):
        value = (form.get(name) or "").strip()
        if not value or len(value) > limit:
            raise ValidationError(f"{label} الزامی است (حداکثر {limit} نویسه).")
        text[name] = value
    try:
        category = Category(form.get("category"))
        start = datetime.fromisoformat(form.get("start_time") or "")
        end = datetime.fromisoformat(form.get("end_time") or "")
        capacity = int(form.get("capacity") or "")
    except ValueError:
        raise ValidationError("دسته‌بندی، زمان‌ها و ظرفیت را درست وارد کنید.") from None
    if start.tzinfo or end.tzinfo:
        raise ValidationError("زمان را بدون منطقه زمانی وارد کنید.")
    if not 1 <= capacity <= MAX_CAPACITY:
        raise ValidationError(f"ظرفیت باید بین ۱ و {MAX_CAPACITY} باشد.")
    if end <= start:
        raise ValidationError("زمان پایان باید بعد از زمان شروع باشد.")
    return EventData(category=category, start_time=start, end_time=end, capacity=capacity, **text)


def create(organizer, data):
    if organizer.role != Role.ORGANIZER:
        raise PermissionDenied("فقط برگزارکننده می‌تواند رویداد بسازد.")
    _ensure_future(data.start_time)
    with transaction():
        event = Event(organizer_id=organizer.id, **vars(data))
        db.session.add(event)
    return event


def update(organizer, event_id, data):
    organizer_id = organizer.id
    with transaction():
        event = _lock_editable(organizer_id, event_id)
        _ensure_future(data.start_time)
        confirmed = registration_service.confirmed_count(event.id)
        if data.capacity < confirmed:  # R6
            raise BusinessRuleError(
                f"ظرفیت نمی‌تواند کمتر از تعداد ثبت‌نام‌های قطعی ({confirmed}) باشد."
            )
        for name, value in vars(data).items():
            setattr(event, name, value)
        db.session.flush()
        registration_service.promote_waitlisted(event)  # a larger capacity frees seats
    return event


def cancel(organizer, event_id):
    """R7: the event is flagged, never deleted, so registrations stay visible."""
    organizer_id = organizer.id
    with transaction():
        _lock_editable(organizer_id, event_id).is_cancelled = True


def get_owned(organizer, event_id):
    event = db.session.get(Event, event_id)
    if event is None:
        raise NotFound("رویداد پیدا نشد.")
    if event.organizer_id != organizer.id:
        raise PermissionDenied("این رویداد متعلق به شما نیست.")
    return event


def get_visible(event_id, user):
    """Cancelled events are visible only to their owner, admins and registrants."""
    event = db.session.get(Event, event_id)
    if event is None:
        raise NotFound("رویداد پیدا نشد.")
    if event.is_cancelled:
        allowed = user.is_authenticated and (
            user.role == Role.ADMIN
            or event.organizer_id == user.id
            or registration_service.find(user.id, event.id) is not None
        )
        if not allowed:
            raise NotFound("رویداد پیدا نشد.")
    return event


def has_started(event):
    return clock.now() >= event.start_time


def remaining_seats(event):
    return max(event.capacity - registration_service.confirmed_count(event.id), 0)


def list_upcoming(query="", category=""):
    """Public list: future, non-cancelled events (R7) as (event, remaining seats)."""
    statement = db.select(Event).where(
        Event.is_cancelled.is_(False), Event.start_time > clock.now()
    )
    if query:
        statement = statement.where(
            db.func.lower(Event.title).contains(query.lower(), autoescape=True)
        )
    if category in {item.value for item in Category}:
        statement = statement.where(Event.category == Category(category))
    return _with_seats(db.session.scalars(statement.order_by(Event.start_time)).all())


def list_for_organizer(organizer_id):
    events = db.session.scalars(
        db.select(Event).filter_by(organizer_id=organizer_id).order_by(Event.start_time.desc())
    ).all()
    return _with_counts(events)


def list_all():
    return _with_counts(db.session.scalars(db.select(Event).order_by(Event.start_time.desc())).all())


def _with_counts(events):
    """(event, confirmed, waitlisted) using one query for all counts."""
    counts = _counts([event.id for event in events])
    return [
        (
            event,
            counts.get((event.id, RegistrationStatus.CONFIRMED), 0),
            counts.get((event.id, RegistrationStatus.WAITLISTED), 0),
        )
        for event in events
    ]


def _with_seats(events):
    return [
        (event, max(event.capacity - confirmed, 0))
        for event, confirmed, _ in _with_counts(events)
    ]


def _counts(event_ids):
    rows = db.session.execute(
        db.select(Registration.event_id, Registration.status, db.func.count())
        .where(Registration.event_id.in_(event_ids))
        .group_by(Registration.event_id, Registration.status)
    )
    return {(event_id, status): total for event_id, status, total in rows}


def _lock_editable(organizer_id, event_id):
    event = lock(Event, event_id)
    if event.organizer_id != organizer_id:
        raise PermissionDenied("این رویداد متعلق به شما نیست.")
    if event.is_cancelled:
        raise BusinessRuleError("رویداد لغو‌شده قابل تغییر نیست.")
    if has_started(event):
        raise BusinessRuleError("رویداد آغازشده قابل تغییر یا لغو نیست.")
    return event


def _ensure_future(start_time):
    if start_time <= clock.now():
        raise ValidationError("زمان شروع باید در آینده باشد.")
