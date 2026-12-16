"""No live reminder is saved by an LLM tool. Only a separate confirmed turn commits it."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .proactive_config import revision
from .proactive_people import recipient_ids, display_name, normalize_satellites
from .proactive_store import normalize_trigger
from .proactive_travel import effective_buffers, parse_arrival
from .proactive_people import common_buffers
from .proactive_calendar import revalidate_calendar
from .proactive_context import validate_sources, describe_briefing
from .proactive_draft import normalize_reply, is_affirmative
from .proactive_relative_time import resolve_relative_time
import re

CHANNELS = ("phone", "voice", "conversation", "both")


def is_confirmation(text):
    """An entire, unconditional answer to the current yes/no question."""
    if not isinstance(text, str) or "?" in text:
        return False
    return is_affirmative(text) or normalize_reply(text) in {
        "igen", "igen mentsd el", "mentsd el az emlékeztetőt", "mentsd el",
        "jóváhagyom", "igen jóváhagyom", "jóváhagyom köszönöm",
        "igen köszönöm", "igen kérlek", "igen úgy jó", "igen legyen így",
        "rendben", "rendben mentsd el", "rendben köszönöm", "jó legyen így",
        "jó mentsd el", "legyen így", "úgy jó", "mehet", "igen mehet",
        "oké", "persze",
    }


def revise_confirmation_time(hass, entry, proposal, text):
    """Re-prepare a clear elapsed-time correction; never commit the old draft.

    Only an ordinary time-based creation can use this narrow local path.
    Other changes must be clarified/re-requested rather than guessed.
    """
    if proposal.get("operation") == "cancel" or proposal.get("trigger", {}).get("type") != "time":
        return None
    if not isinstance(text, str) or len(text) > 160 or text.rstrip().endswith("?"):
        return None
    answer = " ".join(text.casefold().strip(" !?.").split())
    # Do not strip a bare negation: 'nem tíz perc múlva' is not a new deadline.
    answer = re.sub(r"^(?:igen,?\s+de\s+|nem,\s+)(?=(?:inkább|legyen)\b)", "", answer)
    answer = re.sub(r"^(?:inkább(?:\s+legyen)?|legyen)\s+", "", answer)
    answer = re.sub(r"\s+legyen$", "", answer)
    relative = resolve_relative_time(answer, clarification=True)
    if not relative:
        return None
    if revision(entry.options) != proposal["revision"]:
        raise ValueError("A beállítások megváltoztak.")
    trigger = dict(proposal["trigger"], at=relative["value"])
    return prepare(hass, entry, proposal["recipient"], proposal["message"],
                   trigger, proposal["channel"])


def validate_fixed_trip(hass, entry, trigger, recipient=None):
    if not entry.options.get("proactive_waze_enabled") or not hass.services.has_service("waze_travel_time", "get_travel_times"):
        raise ValueError("A Waze nem elérhető vagy nincs engedélyezve.")
    if parse_arrival(trigger["arrival_at"]) <= datetime.now(timezone.utc):
        raise ValueError("Jövőbeli érkezés szükséges.")
    for key in ("origin", "destination"):
        value = trigger[key]
        # Dynamic origin is limited to the exact authorized recipient.
        if key == "origin" and value.startswith("person."):
            if value != recipient or value not in recipient_ids(entry.options) or hass.states.get(value) is None:
                raise ValueError("Csak a kiválasztott címzett helyzete használható.")
            continue
        # Other route entities must be fixed existing zones.
        if re.fullmatch(r"[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+", value):
            if not value.startswith("zone.") or hass.states.get(value) is None:
                raise ValueError("Hangutasítással csak rögzített cím vagy létező zóna választható.")
    link = trigger.get("calendar")
    if link and link["entity_id"] not in entry.options.get("proactive_calendars", []):
        raise ValueError("A naptár nincs engedélyezve.")
    return trigger


def prepare(hass, entry, recipient, message, trigger, channel=None):
    opts = entry.options
    if not opts.get("proactive_enabled") or not opts.get("proactive_delivery_enabled"):
        raise ValueError("A tényleges kézbesítés nincs engedélyezve.")
    mapping = recipient_ids(opts)
    if recipient not in mapping or hass.states.get(recipient) is None:
        raise ValueError("Egyértelmű, konfigurált címzett szükséges.")
    if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
        raise ValueError("Érvénytelen emlékeztető.")
    trigger = normalize_trigger(trigger)
    if trigger["type"] == "travel":
        validate_fixed_trip(hass, entry, trigger, recipient)
    if trigger["type"] == "time" and datetime.fromisoformat(trigger["at"]) <= datetime.now(timezone.utc):
        raise ValueError("Jövőbeli időpont szükséges.")
    if trigger["type"] == "state" and hass.states.get(trigger["entity_id"]) is None:
        raise ValueError("Az entitás nem elérhető.")
    explicit_channel = channel is not None
    if channel is None:
        channel = ("voice" if opts.get("proactive_travel_voice") is True else "phone") if trigger["type"] == "travel" else "both"
    if channel not in CHANNELS:
        raise ValueError("Érvénytelen értesítési mód.")
    if "briefing" in trigger:
        if channel == "conversation":
            raise ValueError("Az aktuális tájékoztatás csak egyirányú bemondás vagy telefonos jelzés lehet.")
        validate_sources(hass, entry, trigger["briefing"])
    phone = mapping[recipient]
    phone_ok = bool(phone and hass.states.get(phone) is not None
                    and hass.services.has_service("notify", "send_message"))
    if (channel in ("phone", "both") or (channel == "voice" and trigger["type"] == "travel")) and not phone_ok:
        raise ValueError("A címzetthez nincs elérhető telefonos célpont rendelve.")
    if channel not in ("phone", "both"):
        satellites = normalize_satellites(opts.get("proactive_satellites", []))
        if channel == "voice" and trigger["type"] == "travel":
            satellites = satellites[:1]
        if not satellites or not any(hass.states.get(s) is not None for s in satellites):
            raise ValueError("Nincs kiválasztott hangasszisztens.")
        service = "start_conversation" if channel == "conversation" else "announce"
        if not hass.services.has_service("assist_satellite", service):
            raise ValueError("A hangos művelet nem elérhető.")
        if channel == "conversation" and not opts.get("proactive_conversation_enabled"):
            raise ValueError("A kezdeményezett párbeszéd nincs engedélyezve.")
    return {"recipient": recipient, "message": message.strip(), "trigger": trigger,
            "channel": channel, "revision": revision(opts),
            **({"explicit_channel": explicit_channel} if trigger["type"] == "travel" else {})}


def _entity_aliases(hass, entity_id):
    """Only explicit HA aliases, never an AI-invented label."""
    try:
        from homeassistant.helpers import entity_registry
        entry = entity_registry.async_get(hass).async_get(entity_id)
        return [alias for alias in (entry.aliases if entry else ())
                if isinstance(alias, str) and 0 < len(alias.strip()) <= 80]
    except (ImportError, AttributeError):
        return []


def _entity_label(hass, entity_id, request_text):
    if request_text:
        matches = [alias.strip() for alias in _entity_aliases(hass, entity_id)
                   if re.search(r"(?<!\w)" + re.escape(alias.strip()) + r"(?!\w)",
                                request_text, re.IGNORECASE)]
        if matches:
            return sorted(matches, key=lambda a: (-len(a), a.casefold(), a))[0]
    return display_name(hass, entity_id)


def _article(name):
    return "az" if name[:1].casefold() in "aáeéiíoóöőuúüű" else "a"


def _sentence(text):
    text = text.strip()
    return text if text.endswith((".", "!", "?", "…")) else text + "."


def _state_condition(hass, trigger, request_text):
    entity = trigger["entity_id"]
    name = _entity_label(hass, entity, request_text)
    subject = f"{_article(name)} {name}"
    state = trigger["to"]
    domain = entity.partition(".")[0]
    if state in ("on", "off"):
        if domain == "light":
            verb = "felkapcsolódik" if state == "on" else "lekapcsolódik"
            return f"Amikor {verb} {subject}"
        if domain in ("switch", "fan", "input_boolean", "humidifier", "siren"):
            verb = "bekapcsol" if state == "on" else "kikapcsol"
            return f"Amikor {verb} {subject}"
        if domain == "binary_sensor":
            verb = "aktív lesz" if state == "on" else "inaktív lesz"
            return f"Amikor {subject} {verb}"
    # Other state values are not translated speculatively: preserve the
    # actual target, e.g. a custom sensor state or media player mode.
    return f"Amikor {subject} állapota erre változik: {state}"


def _travel_place(hass, trigger, point):
    """Say one actual proposed place, retaining meaningful disambiguation."""
    requested = trigger[point]
    if requested == "zone.home":
        return "otthon"
    if requested.startswith("zone."):
        return display_name(hass, requested)
    # The resolved label is the actual candidate to approve. The model
    # supplies a concise localized label; never hide a different candidate.
    resolved = trigger.get(point + "_resolved")
    coordinates = trigger.get(point + "_coordinates")
    if resolved:
        parts = [part.strip() for part in resolved.split(",")]
        if len(parts) == 2 and parts[1] and re.match(
                r"^" + re.escape(parts[1]) + r"(?=[\s-])", parts[0], re.I):
            return parts[0]
        return resolved
    if coordinates and coordinates != requested:
        return f"{requested} (koordináták: {coordinates})"
    return requested


def _describe_travel(hass, proposal, options):
    """Lead with the warning; speak only decision-relevant details.

    The stored trigger and channel are unchanged. Explicit fixed origin,
    custom message, calendar event and per-trip overrides stay audible.
    A preview is an estimate, never a promise of timely arrival.
    """
    trigger = proposal["trigger"]
    recipient = display_name(hass, proposal["recipient"])
    dest = _travel_place(hass, trigger, "destination")
    tz = ZoneInfo(hass.config.time_zone)
    today = datetime.now(tz).date()
    at = parse_arrival(trigger["arrival_at"]).astimezone(tz)

    def label(value):
        clock = f"{value.hour} óra"
        if value.minute:
            clock += f" {value.minute} perc"
        return clock if value.date() == today else f"{value:%Y.%m.%d.}, {clock}"

    preview = proposal.get("travel_preview") or {}
    unreachable = bool(preview.get("arrival_unreachable"))
    overdue = bool(preview.get("departure_overdue"))
    due = bool(preview.get("reminder_due"))
    parts = []
    if unreachable:
        parts.append(f"{recipient} kért érkezése a Waze szerint nem tartható.")
        parts.append(f"Úti cél: {dest}.")
    elif overdue:
        parts.append(f"{recipient} tervezett indulási ideje már elmúlt.")
        parts.append(f"Úti cél: {dest}.")
    elif due:
        parts.append(f"{recipient}, ideje készülődni.")
        parts.append(f"Úti cél: {dest}.")
    else:
        parts.append(f"{recipient} indulási emlékeztetője: {dest}.")
    if not trigger["origin"].startswith("person."):
        parts.append(f"Indulás: {_travel_place(hass, trigger, 'origin')}.")
    if preview:
        parts.append(f"A Waze szerint {preview['travel_minutes']} perc az út.")
    else:
        parts.append("A Waze alapján számolom ki az indulást.")
    parts.append(f"Kért érkezés: {label(at)}.")
    if unreachable:
        earliest = parse_arrival(preview["earliest_arrival_at"]).astimezone(tz)
        parts.append(f"Azonnali indulással a legkorábbi érkezés: {label(earliest)}.")
    # Default buffers and channels remain in structured data but do not
    # burden every confirmation. Explicit zero is an important override.
    if "preparation" in trigger or "arrival_buffer" in trigger:
        buffer, prep = effective_buffers(trigger, common_buffers(options))
        overrides = []
        if "preparation" in trigger:
            overrides.append(f"{prep} perc készülődés")
        if "arrival_buffer" in trigger:
            overrides.append(f"{buffer} perc érkezési tartalék")
        parts.append("Beállítás: " + ", ".join(overrides) + ".")
    if trigger.get("calendar"):
        parts.append(_sentence(f'Naptári esemény: {trigger["calendar"]["title"]}'))
    message = _sentence(proposal["message"])
    if message != "Indulási emlékeztető.":
        parts.append("Üzenet: " + message)
    default_channel = "voice" if options.get("proactive_travel_voice") is True else "phone"
    channel = proposal["channel"]
    if proposal.get("explicit_channel") or channel != default_channel:
        parts.append({
            "phone": "Csak telefonon szólok.",
            "voice": "Telefonon és otthon, ha lehetséges, hangosan szólok.",
            "conversation": "Választ is várok a hangasszisztensen; szükség esetén telefonon szólok, ha elérhető.",
        }[channel])
    parts.append("Ennek ellenére mentsem?" if unreachable or overdue else "Mentsem az emlékeztetőt?")
    return " ".join(parts)


def describe(hass, proposal, options=None, request_text=""):
    """Natural Hungarian, based exclusively on the validated proposal."""
    trigger = proposal["trigger"]
    recipient = display_name(hass, proposal["recipient"])
    message = _sentence(proposal["message"])
    if proposal.get("operation") == "cancel":
        at = trigger.get("at") or trigger.get("arrival_at")
        when = (" (" + datetime.fromisoformat(at).astimezone(ZoneInfo(hass.config.time_zone)).strftime("%Y.%m.%d. %H:%M") + ")") if at else ""
        return f"Visszavonjam {recipient} emlékeztetőjét{when}: {message}"
    if trigger["type"] == "time":
        at = datetime.fromisoformat(trigger["at"]).astimezone(ZoneInfo(hass.config.time_zone))
        intro = f"{at:%Y.%m.%d. %H:%M} időpontban {recipient} ezt az emlékeztetőt kapja: "
    elif trigger["type"] == "travel":
        return _describe_travel(hass, proposal, options or {})
    else:
        intro = f"{_state_condition(hass, trigger, request_text)}, {recipient} ezt az emlékeztetőt kapja: "
    mode = {
        "phone": "Telefonos értesítést küldök.",
        "both": "Telefonon szólok, és ha otthon van a címzett, az elsődleges hangasszisztensen is.",
        "voice": "A jelzés közös hangos bemondás lesz, szükség esetén telefonos értesítés, ha elérhető.",
        "conversation": "A közös hangasszisztensen szólok, és választ is várok. Szükség esetén telefonos értesítést küldök, ha elérhető.",
    }[proposal["channel"]]
    context = ""
    if "briefing" in trigger:
        context = " Frissen, a jelzéskor olvasom ki: " + describe_briefing(hass, trigger["briefing"]) + ". "
    return f"{intro}{message + ' ' if message else ''}{context}{mode} Mentsem az emlékeztetőt?"


async def commit(hass, entry, registry, proposal):
    def check_revision():
        if revision(entry.options) != proposal["revision"]:
            raise ValueError("A beállítások megváltoztak.")

    check_revision()
    if proposal.get("operation") == "cancel":
        if not entry.options.get("proactive_enabled"):
            raise ValueError("A proaktív működés nincs engedélyezve.")
        def check_cancel():
            check_revision()
            if not entry.options.get("proactive_enabled"):
                raise ValueError("A proaktív működés nincs engedélyezve.")

        result = await registry.admin_change(proposal["task_id"], proposal["task_revision"], "cancel",
                                             precondition=check_cancel)
        if result.get("status") != "cancelled":
            raise ValueError("A visszavonás nem igazolt.")
        return result
    current = prepare(hass, entry, proposal["recipient"], proposal["message"], proposal["trigger"], proposal["channel"])
    if current["trigger"]["type"] == "travel":
        if not await revalidate_calendar(hass, entry, current["trigger"]):
            raise ValueError("A naptári esemény megváltozott.")
        if revision(entry.options) != proposal["revision"]:
            raise ValueError("A beállítások megváltoztak.")
        if proposal.get("travel_preview") and current["trigger"]["origin"].startswith("person."):
            from .proactive_travel_task import recipient_position
            recipient_position(hass, current["recipient"])
        current = prepare(hass, entry, proposal["recipient"], proposal["message"], proposal["trigger"], proposal["channel"])
    def check_create():
        # No await or external service call inside the registry precondition.
        # Revalidate the proposal against current settings and entity availability.
        check_revision()
        prepare(hass, entry, proposal["recipient"], proposal["message"],
                proposal["trigger"], proposal["channel"])

    return await registry.create(current["message"], current["trigger"],
                                 recipient=current["recipient"], deliver_enabled=True,
                                 allow_shared_voice=current["channel"] != "phone",
                                 start_conversation=current["channel"] == "conversation",
                                 phone_and_primary=current["channel"] == "both",
                                 precondition=check_create)
