"""Timestamp boundaries for explicitly time-scoped conversation recall.

Only timestamps on user journal turns count. Durable facts have no assertion
date and cannot prove what was said yesterday.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import re

TZ = ZoneInfo("Europe/Budapest")
_SPEECH = r"(?:mondtam|mondtad|mondtunk|beszéltünk|beszélgettünk|kérdeztem|kérdezted|írtam|írtad|említettem|említetted)"
_YESTERDAY = re.compile(
    rf"^\s*(?:emlékszel,?\s+)?(?:(?:mit|miről|mikről|mi(?:t|ről)?)\s+{_SPEECH}\s+tegnap\b|"
    rf"tegnap\s+(?:mit|miről|mikről)\s+{_SPEECH}\b|"
    r"mi\s+volt\s+a\s+tegnapi\s+beszélgetés(?:ünk|ed)?\s+témája\b)", re.I)
_MIXED = re.compile(r"\b(?:és|illetve|valamint)\s+(?:most|jelenleg|hol|mi|mit|milyen|mikor|hány|mennyi|kapcsold|mondd)\b", re.I)


def journal_window(query, now=None):
    """Return yesterday's half-open UTC-epoch range, or None if not scoped."""
    if not isinstance(query, str) or not _YESTERDAY.search(query) or _MIXED.search(query):
        return None
    clock = now or datetime.now(TZ)
    # A naive injected clock denotes Budapest wall time, never host time.
    local = clock.replace(tzinfo=TZ) if clock.tzinfo is None else clock.astimezone(TZ)
    current_midnight = datetime(local.year, local.month, local.day,
                                tzinfo=TZ)
    yesterday = current_midnight - timedelta(days=1)
    return int(yesterday.timestamp()), int(current_midnight.timestamp())


def in_window(turn, window):
    try:
        return window[0] <= int(turn["created"]) < window[1]
    except (TypeError, ValueError, KeyError):
        return False
