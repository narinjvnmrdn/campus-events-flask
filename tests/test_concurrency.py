"""Simultaneous requests must not overbook (R1) or duplicate (R4)."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.extensions import db
from app.services import registration_service as registrations
from app.services.errors import BusinessRuleError


def run_together(app, calls):
    barrier = Barrier(len(calls))

    def worker(call):
        with app.app_context():
            barrier.wait()
            try:
                call()
                return "ok"
            except BusinessRuleError:
                return "rejected"

    with ThreadPoolExecutor(len(calls)) as pool:
        return list(pool.map(worker, calls))  # re-raises unexpected errors


def test_concurrent_registrations_respect_capacity(app, make_user, make_event):
    event_id = make_event(capacity=3).id
    ids = [make_user().id for _ in range(12)]
    db.session.commit()

    results = run_together(app, [lambda i=i: registrations.register(i, event_id) for i in ids])

    assert results == ["ok"] * 12
    assert registrations.confirmed_count(event_id) == 3
    assert len(registrations.waitlist(event_id)) == 9


def test_concurrent_duplicate_requests_create_one_row(app, make_user, make_event):
    event_id = make_event(capacity=3).id
    student_id = make_user().id
    db.session.commit()

    results = run_together(app, [lambda: registrations.register(student_id, event_id)] * 6)

    assert sorted(results) == ["ok"] + ["rejected"] * 5
    assert registrations.confirmed_count(event_id) == 1


def test_concurrent_cancellations_promote_exactly_enough(app, make_user, make_event):
    event_id = make_event(capacity=4).id
    ids = [make_user().id for _ in range(10)]
    for student_id in ids:
        registrations.register(student_id, event_id)
    db.session.commit()

    run_together(app, [lambda i=i: registrations.cancel(i, event_id) for i in ids[:4]])

    db.session.expire_all()
    assert [r.student_id for r in registrations.participants(event_id)] == ids[4:8]
    assert [r.student_id for r in registrations.waitlist(event_id)] == ids[8:]
