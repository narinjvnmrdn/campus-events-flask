"""Registration business rules: R1-R5 (and the registration side of R7)."""
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Event, Registration, RegistrationStatus, Role, User
from . import clock
from .errors import BusinessRuleError, PermissionDenied
from .locking import lock, transaction

CONFIRMED = RegistrationStatus.CONFIRMED
WAITLISTED = RegistrationStatus.WAITLISTED


def register(student_id, event_id):
    try:
        with transaction():
            student = _lock_student(student_id)
            event = lock(Event, event_id)
            _ensure_open(event)  # R5, R7
            if find(student.id, event.id):  # R4
                raise BusinessRuleError("شما قبلاً در این رویداد ثبت‌نام کرده‌اید.")

            has_seat = confirmed_count(event.id) < event.capacity  # R1
            registration = Registration(
                event_id=event.id,
                student_id=student.id,
                status=CONFIRMED if has_seat else WAITLISTED,  # R2
                created_at=clock.now(),
            )
            db.session.add(registration)
    except IntegrityError:  # unique constraint: last line of defence for R4
        raise BusinessRuleError("شما قبلاً در این رویداد ثبت‌نام کرده‌اید.") from None
    return registration


def cancel(student_id, event_id):
    with transaction():
        student = _lock_student(student_id)
        event = lock(Event, event_id)
        _ensure_open(event)  # R5, R7
        registration = find(student.id, event.id)
        if registration is None:
            raise BusinessRuleError("شما در این رویداد ثبت‌نام ندارید.")
        remove_and_promote(registration, event)


def remove_and_promote(registration, event):
    """Delete a registration and fill the freed seat. The event must be locked."""
    db.session.delete(registration)
    db.session.flush()
    promote_waitlisted(event)


def promote_waitlisted(event):
    """R3: move people from the head of the waiting list into free seats.

    The event must be locked by the caller.
    """
    free = event.capacity - confirmed_count(event.id)
    if free <= 0:
        return
    for registration in waitlist(event.id)[:free]:
        registration.status = CONFIRMED
    db.session.flush()


# Queries


def find(student_id, event_id):
    return db.session.scalar(
        db.select(Registration).filter_by(student_id=student_id, event_id=event_id)
    )


def confirmed_count(event_id):
    return db.session.scalar(
        db.select(db.func.count(Registration.id)).filter_by(event_id=event_id, status=CONFIRMED)
    )


def participants(event_id):
    return _by_status(event_id, CONFIRMED)


def waitlist(event_id):
    """Waiting list in the order people joined it."""
    return _by_status(event_id, WAITLISTED)


def waitlist_position(registration):
    """1-based position, or None for confirmed registrations."""
    if registration is None or registration.status != WAITLISTED:
        return None
    return db.session.scalar(
        db.select(db.func.count(Registration.id)).where(
            Registration.event_id == registration.event_id,
            Registration.status == WAITLISTED,
            Registration.id <= registration.id,
        )
    )


def for_student(student_id):
    """(registration, waitlist position) pairs, including cancelled events (R7)."""
    rows = db.session.scalars(
        db.select(Registration)
        .join(Event)
        .where(Registration.student_id == student_id)
        .order_by(Event.start_time)
    )
    return [(row, waitlist_position(row)) for row in rows]


# Internal helpers


def _by_status(event_id, status):
    return list(
        db.session.scalars(
            db.select(Registration)
            .filter_by(event_id=event_id, status=status)
            .order_by(Registration.id)
        )
    )


def _lock_student(student_id):
    student = lock(User, student_id)
    if student.role != Role.STUDENT or not student.active:
        raise PermissionDenied("فقط دانشجوی فعال می‌تواند ثبت‌نام کند.")
    return student


def _ensure_open(event):
    if event.is_cancelled:
        raise BusinessRuleError("این رویداد لغو شده است.")
    if clock.now() >= event.start_time:
        raise BusinessRuleError("رویداد آغاز شده و ثبت‌نام یا لغو آن ممکن نیست.")
