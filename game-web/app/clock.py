import math
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc)


def count_seconds_left(ends_at):
    """MongoDB gives back a UTC time with no time zone attached."""
    if ends_at is None:
        return None

    time_left = ends_at.replace(tzinfo=timezone.utc) - now()

    return max(0, math.ceil(time_left.total_seconds()))
