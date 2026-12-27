from datetime import datetime
from zoneinfo import ZoneInfo

from flask import current_app


def now():
    """Current local time of the university, without tzinfo (same as stored times)."""
    zone = ZoneInfo(current_app.config["APP_TIMEZONE"])
    return datetime.now(zone).replace(tzinfo=None)
