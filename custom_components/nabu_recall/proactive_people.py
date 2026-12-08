"""Minimal recipient-to-notify mapping; Home Assistant owns the person data."""
import re

PERSON = re.compile(r"person\.[a-z0-9_]+")
NOTIFY = re.compile(r"notify\.[a-z0-9_]+")
SATELLITE = re.compile(r"assist_satellite\.[a-z0-9_]+")


def normalize_recipient(value):
    if value is None:
        return None
    if value == "household" or (isinstance(value, str) and PERSON.fullmatch(value)):
        return value
    raise ValueError("Invalid recipient")


def normalize_recipients(value):
    if not isinstance(value, dict) or len(value) > 50:
        raise ValueError("Invalid recipient mapping")
    for person, target in value.items():
        if not isinstance(person, str) or not PERSON.fullmatch(person):
            raise ValueError("Invalid person")
        if not isinstance(target, str) or (target and not NOTIFY.fullmatch(target)):
            raise ValueError("Invalid notify entity")
    assigned = [target for target in value.values() if target]
    if len(assigned) != len(set(assigned)):
        raise ValueError("A phone target must belong to only one recipient")
    return dict(value)


def recipient_ids(options):
    """Legacy profiles are not authorized for live delivery."""
    return normalize_recipients(options.get("proactive_recipients", {}))


def display_name(hass, person):
    state = hass.states.get(person)
    if state is None:
        return person
    return str(state.attributes.get("friendly_name") or person)[:80]


def common_buffers(options):
    return {"arrival_buffer": options.get("proactive_arrival_buffer", 15),
            "preparation": options.get("proactive_preparation", 10)}


def normalize_satellites(value, primary=None):
    if not isinstance(value, list) or len(value) > 20 or any(
            not isinstance(item, str) or not SATELLITE.fullmatch(item) for item in value):
        raise ValueError("Invalid satellites")
    result = list(dict.fromkeys(value))
    if primary:
        if primary not in result:
            raise ValueError("Primary must be selected")
        result = [primary] + [item for item in result if item != primary]
    return result


def recipient_names(hass, options):
    """Use only configured, existing Persons and their explicit HA aliases."""
    try:
        from homeassistant.helpers import entity_registry
        registry = entity_registry.async_get(hass)
    except (ImportError, AttributeError):
        registry = None
    names = {}
    for person in recipient_ids(options):
        if hass.states.get(person) is None:
            continue
        aliases = [display_name(hass, person)]
        entry = registry.async_get(person) if registry is not None else None
        if entry is not None:
            aliases.extend(a for a in entry.aliases if isinstance(a, str) and a.strip())
        names[person] = list(dict.fromkeys(aliases))
    return names


def resolve_recipient(text, names):
    """Accept an exact configured name/alias, including common Hungarian suffixes."""
    if not isinstance(text, str):
        return None
    if text in names:
        return text
    # An explicit entity ID must never fall back to another person's alias.
    if PERSON.fullmatch(text):
        return None
    answer = " ".join(text.casefold().strip(" !?.").split())
    answer = re.sub(r"^pontosítás[:,]?\s+", "", answer)
    matches = set()
    for person, aliases in names.items():
        for alias in aliases:
            name = " ".join(alias.casefold().split())
            forms = {name, *(name + suffix for suffix in ("t", "ot", "et", "öt", "nak", "nek"))}
            # Hungarian vowel lengthening before the accusative/dative suffix.
            if name.endswith(("a", "e")):
                stem = name[:-1] + ("á" if name.endswith("a") else "é")
                forms.update(stem + suffix for suffix in ("t", "nak", "nek"))
            if answer in forms:
                matches.add(person)
    return next(iter(matches)) if len(matches) == 1 else None
