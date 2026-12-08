"""Voice policy for proactive announcements, independent of emergency automations."""
import re

DEFAULT_START = "08:00"
DEFAULT_END = "22:00"


def clock_minutes(value):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value):
        raise ValueError("Invalid HH:MM time")
    hours, minutes = map(int, value.split(":"))
    return hours * 60 + minutes


def voice_allowed(now, start=DEFAULT_START, end=DEFAULT_END):
    """Start inclusive, end exclusive; equal endpoints disable auto speech."""
    first, last = clock_minutes(start), clock_minutes(end)
    minute = now.hour * 60 + now.minute
    if first < last:
        return first <= minute < last
    if first > last:
        return minute >= first or minute < last
    return False
