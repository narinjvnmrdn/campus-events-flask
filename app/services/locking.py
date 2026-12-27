"""Portable row locking for check-then-write operations.

The first write of the transaction is an UPDATE of the row to protect:
PostgreSQL locks that row and SQLite locks the database, in both cases until
commit/rollback. Everything read afterwards is therefore up to date.

Lock order to avoid deadlocks: user first, then events by ascending id.
"""
from contextlib import contextmanager

from ..extensions import db
from .errors import NotFound


@contextmanager
def transaction():
    """Start a fresh transaction, commit on success, roll back on any error."""
    db.session.commit()  # end the read transaction opened while loading the request
    try:
        yield
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def lock(model, row_id):
    result = db.session.execute(
        db.update(model)
        .where(model.id == row_id)
        .values(lock_version=model.lock_version + 1)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        raise NotFound("مورد درخواستی پیدا نشد.")
    return db.session.get(model, row_id, populate_existing=True)
