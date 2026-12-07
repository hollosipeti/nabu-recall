"""No live reminder is saved by an LLM tool. Only a separate confirmed turn commits it."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from .proactive_config import revision
from .proactive_people import recipient_ids, display_name, normalize_satellites
from .proactive_store import normalize_trigger

CHANNELS = ("phone", "voice", "conversation")


def is_confirmation(text):
    return " ".join(text.casefold().strip(" !?.").split()) in {
        "igen", "igen, mentsd el", "igen mentsd el", "mentsd el az emlékeztetőt",
        "jóváhagyom", "igen, jóváhagyom", "igen jóváhagyom"}


def prepare(hass, entry, recipient, message, trigger, channel="phone"):
    opts = entry.options
    if not opts.get("proactive_enabled") or not opts.get("proactive_delivery_enabled"):
        raise ValueError("A tényleges kézbesítés nincs engedélyezve.")
    mapping = recipient_ids(opts)
    if recipient not in mapping or hass.states.get(recipient) is None:
        raise ValueError("Egyértelmű, konfigurált címzett szükséges.")
    if not isinstance(message, str) or not 0 < len(message.strip()) <= 500:
        raise ValueError("Érvénytelen emlékeztető.")
    trigger = normalize_trigger(trigger)
    if trigger["type"] not in ("time", "state"):
        raise ValueError("Ez a hangvezérlés még csak időpontot vagy állapotváltozást támogat.")
    if trigger["type"] == "time" and datetime.fromisoformat(trigger["at"]) <= datetime.now(timezone.utc):
        raise ValueError("Jövőbeli időpont szükséges.")
    if trigger["type"] == "state" and hass.states.get(trigger["entity_id"]) is None:
        raise ValueError("Az entitás nem elérhető.")
    if channel not in CHANNELS:
        raise ValueError("Érvénytelen értesítési mód.")
    phone = mapping[recipient]
    phone_ok = bool(phone and hass.states.get(phone) is not None
                    and hass.services.has_service("notify", "send_message"))
    if channel == "phone" and not phone_ok:
        raise ValueError("A címzetthez nincs elérhető telefonos célpont rendelve.")
    if channel != "phone":
        satellites = normalize_satellites(opts.get("proactive_satellites", []))
        if not satellites or not any(hass.states.get(s) is not None for s in satellites):
            raise ValueError("Nincs kiválasztott hangasszisztens.")
        service = "start_conversation" if channel == "conversation" else "announce"
        if not hass.services.has_service("assist_satellite", service):
            raise ValueError("A hangos művelet nem elérhető.")
        if channel == "conversation" and not opts.get("proactive_conversation_enabled"):
            raise ValueError("A kezdeményezett párbeszéd nincs engedélyezve.")
    return {"recipient": recipient, "message": message.strip(), "trigger": trigger,
            "channel": channel, "revision": revision(opts)}


def describe(hass, proposal):
    trigger = proposal["trigger"]
    if trigger["type"] == "time":
        at = datetime.fromisoformat(trigger["at"]).astimezone(ZoneInfo(hass.config.time_zone))
        condition = at.strftime("%Y.%m.%d. %H:%M")
    else:
        condition = f'{display_name(hass, trigger["entity_id"])} állapota erre változik: {trigger["to"]}'
    mode = {"phone": "telefonos értesítés", "voice": "közös hangos bemondás, szükség esetén telefonos értesítés",
            "conversation": "közös hangos párbeszéd, szükség esetén telefonos értesítés"}[proposal["channel"]]
    return (f'{display_name(hass, proposal["recipient"])}. {condition}. '
            f'{proposal["message"]}. Mód: {mode}. Mentsem az emlékeztetőt?')


async def commit(hass, entry, registry, proposal):
    if revision(entry.options) != proposal["revision"]:
        raise ValueError("A beállítások megváltoztak.")
    current = prepare(hass, entry, proposal["recipient"], proposal["message"], proposal["trigger"], proposal["channel"])
    return await registry.create(current["message"], current["trigger"],
                                 recipient=current["recipient"], deliver_enabled=True,
                                 allow_shared_voice=current["channel"] != "phone",
                                 start_conversation=current["channel"] == "conversation")
