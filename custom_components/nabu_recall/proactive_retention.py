"""Bounded reminder history retention, independent of delivery."""
DEFAULT_DAYS = 14
CHOICES = (0, 7, 14, 30, 45, 90)


def validate_days(value):
    if type(value) is not int or value not in CHOICES:
        raise ValueError("Invalid history retention")
    return value


def retention_days(options):
    return validate_days(options.get("proactive_history_days", DEFAULT_DAYS))
