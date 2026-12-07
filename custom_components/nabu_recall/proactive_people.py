"""Recipient configuration; no speaker authentication or automatic delivery."""
import re

PERSON = re.compile(r"person\.[a-z0-9_]+")
SCRIPT = re.compile(r"script\.[a-z0-9_]+")
SATELLITE = re.compile(r"assist_satellite\.[a-z0-9_]+")


def normalize_profiles(value):
    """Use existing HA entities. Scripts are administrator-configured adapters."""
    if not isinstance(value, dict) or len(value) > 50:
        raise ValueError("Invalid recipient profiles")
    result = {}
    for person, profile in value.items():
        if not isinstance(person, str) or not PERSON.fullmatch(person) or not isinstance(profile, dict):
            raise ValueError("Invalid person")
        if set(profile) - {"name", "notify_script", "satellites", "arrival_buffer", "preparation"}:
            raise ValueError("Unknown profile field")
        name = profile.get("name", "")
        script = profile.get("notify_script", "")
        satellites = profile.get("satellites", [])
        if not isinstance(name, str) or not name.strip() or len(name) > 80:
            raise ValueError("Invalid name")
        if not isinstance(script, str) or (script and not SCRIPT.fullmatch(script)):
            raise ValueError("Invalid notification script")
        if not isinstance(satellites, list) or len(satellites) > 20 or any(not isinstance(s, str) or not SATELLITE.fullmatch(s) for s in satellites):
            raise ValueError("Invalid satellite list")
        arrival = profile.get("arrival_buffer", 15)
        prep = profile.get("preparation", 10)
        if any(type(n) is not int or not 0 <= n <= 120 for n in (arrival, prep)):
            raise ValueError("Invalid time buffer")
        result[person] = {"name": name.strip(), "notify_script": script,
                          "satellites": list(dict.fromkeys(satellites)),
                          "arrival_buffer": arrival, "preparation": prep}
    return result


def normalize_recipient(value):
    if value is None:
        return None
    if value == "household" or (isinstance(value, str) and PERSON.fullmatch(value)):
        return value
    raise ValueError("Invalid recipient")


def notification_plan(task, profiles, person_state):
    """Return a plan only; never infer room or broadcast private reminders."""
    recipient = task.get("recipient")
    profile = profiles.get(recipient)
    if not profile:
        return {}
    if task.get("allow_shared_voice") is True and person_state == "home" and profile["satellites"]:
        return {"channel": "voice", "targets": profile["satellites"]}
    if profile["notify_script"]:
        return {"channel": "script", "target": profile["notify_script"]}
    return {}
