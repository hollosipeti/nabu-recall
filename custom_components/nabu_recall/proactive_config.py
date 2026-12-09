"""Only proactive options may be edited through the authenticated APP channel."""
import hashlib
import json
import re
from .proactive_people import normalize_recipients, normalize_satellites, common_buffers, display_name
from .proactive_voice_policy import clock_minutes, DEFAULT_START, DEFAULT_END
from .proactive_retention import retention_days, validate_days

FLAGS = ("proactive_enabled", "proactive_delivery_enabled", "proactive_waze_enabled",
         "proactive_conversation_enabled", "proactive_voice_both", "proactive_travel_voice")
FIELDS = set(FLAGS) | {"proactive_recipients", "proactive_satellites", "proactive_calendars",
                       "proactive_arrival_buffer", "proactive_preparation",
                       "proactive_voice_start", "proactive_voice_end", "proactive_history_days"}
DOMAINS = ("person", "notify", "assist_satellite", "calendar")


def revision(options):
    return hashlib.sha256(json.dumps(dict(options), sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def read_config(hass, entry):
    opts = entry.options
    values = {key: opts.get(key) is True for key in FLAGS}
    values.update(proactive_recipients=normalize_recipients(opts.get("proactive_recipients", {})),
                  proactive_satellites=normalize_satellites(opts.get("proactive_satellites", [])),
                  proactive_calendars=list(opts.get("proactive_calendars", [])),
                  proactive_history_days=retention_days(opts),
                  proactive_voice_start=opts.get("proactive_voice_start", DEFAULT_START),
                  proactive_voice_end=opts.get("proactive_voice_end", DEFAULT_END),
                  proactive_arrival_buffer=common_buffers(opts)["arrival_buffer"],
                  proactive_preparation=common_buffers(opts)["preparation"])
    choices = {}
    for domain in DOMAINS:
        states = hass.states.async_all(domain)
        choices[domain] = [{"id": state.entity_id, "name": display_name(hass, state.entity_id)}
                           for state in sorted(states, key=lambda s: s.entity_id)[:200]]
    return {"revision": revision(opts), "values": values, "choices": choices}


def validate_config(hass, value):
    if not isinstance(value, dict) or set(value) != FIELDS:
        raise ValueError("Invalid configuration fields")
    if any(type(value[key]) is not bool for key in FLAGS):
        raise ValueError("Invalid switches")
    for key in ("proactive_arrival_buffer", "proactive_preparation"):
        if type(value[key]) is not int or not 0 <= value[key] <= 120:
            raise ValueError("Invalid buffer")
    validate_days(value["proactive_history_days"])
    for key in ("proactive_voice_start", "proactive_voice_end"):
        clock_minutes(value[key])
    recipients = normalize_recipients(value["proactive_recipients"])
    satellites = normalize_satellites(value["proactive_satellites"])
    calendars = value["proactive_calendars"]
    if not isinstance(calendars, list) or len(calendars) > 100 or any(
        not isinstance(c, str) or not re.fullmatch(r"calendar\.[a-z0-9_]+", c) for c in calendars
    ):
        raise ValueError("Invalid calendars")
    targets = list(recipients) + [n for n in recipients.values() if n] + satellites + calendars
    if any(hass.states.get(target) is None for target in targets):
        raise ValueError("Selected entity no longer exists")
    return dict(value, proactive_recipients=recipients, proactive_satellites=satellites,
                proactive_calendars=list(dict.fromkeys(calendars)))


def apply_config(hass, entry, expected, values):
    """No await between revision check and HA update; never overwrite unrelated options."""
    if entry.options.get("proactive_app_edit") is not True:
        raise PermissionError("APP editing disabled")
    if expected != revision(entry.options):
        raise RuntimeError("Configuration changed; reload")
    if "proactive_people" in entry.options:
        raise ValueError("Complete legacy migration in HA first")
    updates = validate_config(hass, values)
    # A changed routing configuration must be reviewed before enabling live delivery.
    routing = ("proactive_recipients", "proactive_satellites", "proactive_voice_both", "proactive_travel_voice")
    if updates["proactive_delivery_enabled"] and any(updates[k] != entry.options.get(k, {} if k == routing[0] else [] if k == routing[1] else False) for k in routing):
        raise ValueError("Disable delivery before changing notification targets")
    hass.config_entries.async_update_entry(entry, options={**entry.options, **updates})
    return read_config(hass, entry)
