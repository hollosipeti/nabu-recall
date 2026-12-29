"""Opt-in Google Calendar extension; reuse the loaded HA Google OAuth session."""
import logging
import asyncio
from contextlib import AsyncExitStack
from hashlib import sha256
from datetime import datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo
from urllib.parse import quote

from .calendar_mutation import parse_bound, validate_recurrence

_LOGGER = logging.getLogger(__name__)
_BASE = "https://www.googleapis.com/calendar/v3/calendars/"


def google_target(hass, entity_id, enabled):
    """Fail closed on unsupported HA internals, read-only or filtered calendars."""
    if not enabled:
        return None
    try:
        from homeassistant.components.calendar.const import DATA_COMPONENT, CalendarEntityFeature
        from homeassistant.helpers import entity_registry as er
        registry = er.async_get(hass)
        record = registry.async_get(entity_id)
        if record is None or record.platform != "google":
            return None
        entry = hass.config_entries.async_get_entry(record.config_entry_id)
        component = hass.data.get(DATA_COMPONENT)
        entity = component.get_entity(entity_id) if component is not None else None
        if entry is None or entry.domain != "google" or entity is None:
            return None
        if not entity.available or not entity.supported_features & CalendarEntityFeature.CREATE_EVENT:
            return None
        desc = getattr(entity, "entity_description", None)
        if desc is None or getattr(desc, "read_only", True) or getattr(desc, "search", None) or getattr(desc, "event_type", None):
            return None
        service = getattr(getattr(entry, "runtime_data", None), "service", None)
        # Reuse HA ApiAuthImpl, including the original OAuth session refresh lock.
        auth = getattr(service, "_auth", None)
        calendar_id = getattr(entity, "calendar_id", None)
        if not isinstance(calendar_id, str) or not calendar_id or not callable(getattr(auth, "async_get_access_token", None)):
            return None
        if not callable(getattr(getattr(entity, "coordinator", None), "async_refresh", None)):
            return None
        return entity, auth, calendar_id
    except (AttributeError, ImportError, KeyError, TypeError):
        # Unsupported or unloaded HA integration: never advertise an unsafe write.
        return None


def _bound(raw):
    return parse_bound(raw.get("dateTime") or raw.get("date"))


def match_google_event(items, event, allow_instance=False):
    """HA uid is iCalUID, NOT Google's event id. Reject stale and ambiguous matches."""
    matches = [
        item for item in items
        if item.get("iCalUID") == event.uid
        and item.get("status") != "cancelled"
        and item.get("summary", "") == event.summary
        and _bound(item["start"]) == event.start
        and _bound(item["end"]) == event.end
    ]
    if len(matches) != 1:
        raise ValueError("A Google-esemény nem található vagy időközben megváltozott")
    item = matches[0]
    if item.get("recurrence") or ((item.get("recurringEventId") or event.recurrence_id or event.rrule) and not allow_instance):
        raise ValueError("A Google-esemény ismétlődése nem egyértelmű")
    if allow_instance and (not item.get("recurringEventId") or not item.get("originalStartTime")
                           or item.get("id") != event.recurrence_id):
        raise ValueError("Hiányzik vagy eltér az ismétlődő alkalom azonosítása")
    if allow_instance:
        original = _bound(item["originalStartTime"])
        if isinstance(original, datetime) != isinstance(event.start, datetime):
            raise ValueError("Az eredeti alkalom dátumtípusa eltér")
    if item.get("eventType", "default") != "default" or item.get("locked"):
        raise ValueError("Ez a Google-eseménytípus nem módosítható")
    if not item.get("id") or not item.get("etag"):
        raise ValueError("Hiányzik a Google-esemény azonosítója vagy verziója")
    return item


def patch_body(values, start, end, summary, tz, *, type_changed=False):
    """Write both bounds when moving the start or changing the event type."""
    body = {}
    if "new_title" in values:
        body["summary"] = summary
    if "new_location" in values:
        body["location"] = values["new_location"]
    def bound(value):
        if isinstance(value, datetime):
            return {"dateTime": value.isoformat()}
        return {"date": value.isoformat()}
    if type_changed or "new_start" in values:
        body["start"] = bound(start)
        body["end"] = bound(end)
    elif "new_end" in values:
        body["end"] = bound(end)
    return body



def _local_bound(item, key):
    raw = item[key]
    value = _bound(raw)
    if isinstance(value, datetime):
        zone = raw.get("timeZone") or item["start"].get("timeZone")
        if not zone:
            raise ValueError("Az ismétlődő sorozat időzónája nem ismert")
        return value.astimezone(ZoneInfo(zone))
    return value


def _duration(start, end):
    if isinstance(start, datetime):
        return end.astimezone(timezone.utc) - start.astimezone(timezone.utc)
    return end - start


def _add_duration(start, duration):
    if isinstance(start, datetime):
        return (start.astimezone(timezone.utc) + duration).astimezone(start.tzinfo)
    return start + duration


def series_update_bounds(parent, event, values, start, end):
    """Shift the real parent by the selected instance's local wall-clock delta."""
    base_start, base_end = _local_bound(parent, "start"), _local_bound(parent, "end")
    if "new_start" not in values and "new_end" not in values:
        return base_start, base_end
    timed = isinstance(base_start, datetime)
    if timed:
        anchor = event.start.astimezone(base_start.tzinfo)
        selected = start.astimezone(base_start.tzinfo)
        delta = selected.replace(tzinfo=None) - anchor.replace(tzinfo=None)
    else:
        delta = start - event.start
    new_start = base_start + delta if "new_start" in values else base_start
    # Round-trip detects nonexistent DST wall times instead of silently shifting.
    if timed and new_start.astimezone(timezone.utc).astimezone(base_start.tzinfo).replace(tzinfo=None) != new_start.replace(tzinfo=None):
        raise ValueError("A sorozat kezdőideje az óraátállítás miatt nem létezik")
    duration = _duration(start, end) if "new_end" in values else _duration(base_start, base_end)
    return new_start, _add_duration(new_start, duration)


def provider_rule(rule, start):
    """Accept Google's explicit RFC5545 default week start without widening user rules."""
    parts = rule.upper().split(";")
    if parts.count("WKST=MO") == 1:
        parts.remove("WKST=MO")
    return validate_recurrence(";".join(parts), start)


def series_rule(parent, values, new_start):
    """Only alter recurrence explicitly, or shift a simple weekly day pattern."""
    old = parent.get("recurrence", [])
    if len(old) != 1 or not old[0].startswith("RRULE:"):
        raise ValueError("Összetett ismétlődés időzítése nem módosítható automatikusan")
    old_start = _local_bound(parent, "start")
    rule = provider_rule(old[0][6:], old_start)
    if "new_rrule" in values:
        return ["RRULE:" + validate_recurrence(values["new_rrule"], new_start)]
    parts = dict(part.split("=", 1) for part in rule.split(";"))
    date_changed = new_start.date() != old_start.date() if isinstance(new_start, datetime) else new_start != old_start
    if date_changed:
        if parts["FREQ"] == "WEEKLY" and "BYDAY" in parts:
            days = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
            if "," in parts["BYDAY"]:
                raise ValueError("Többnapos heti ismétlődéshez add meg az új szabályt")
            parts["BYDAY"] = days[new_start.weekday()]
        if any(k in parts for k in ("BYMONTH", "BYMONTHDAY")):
            raise ValueError("A dátumváltáshoz add meg az új ismétlődési szabályt")
    return ["RRULE:" + validate_recurrence(";".join(f"{k}={v}" for k,v in parts.items()), new_start)]



def split_rules(parent, pivot, prior_count, values, start):
    """Split a validated single RRULE; preserve finite count and absolute UNTIL."""
    base = _local_bound(parent, "start")
    old = parent.get("recurrence", [])
    if len(old) != 1 or not old[0].startswith("RRULE:"):
        raise ValueError("Összetett ismétlődési szabály nem választható ketté")
    rule = provider_rule(old[0][6:], base)
    parts = dict(p.split("=", 1) for p in rule.split(";"))
    if prior_count < 1:
        raise ValueError("Az első alkalomtól a teljes sorozat módosítandó")
    if "COUNT" in parts and prior_count >= int(parts["COUNT"]):
        raise ValueError("Az ismétlődés darabszáma nem egyezik")
    if isinstance(pivot, datetime):
        until = (pivot.astimezone(timezone.utc) - timedelta(seconds=1)).strftime("%Y%m%dT%H%M%SZ")
    else:
        until = (pivot - timedelta(days=1)).strftime("%Y%m%d")
    before = {k:v for k,v in parts.items() if k not in ("COUNT","UNTIL")}
    before["COUNT" if "COUNT" in parts else "UNTIL"] = str(prior_count) if "COUNT" in parts else until
    old_rule = ["RRULE:" + validate_recurrence(";".join(f"{k}={v}" for k,v in before.items()), base)]
    if values.get("action") == "delete":
        return old_rule, None
    if "new_rrule" in values:
        return old_rule, ["RRULE:" + validate_recurrence(values["new_rrule"], start)]
    if "COUNT" in parts:
        parts["COUNT"] = str(int(parts["COUNT"]) - prior_count)
    # Anchor the continuation to the selected occurrence; update simple weekly BYDAY
    # when moving to another weekday, otherwise require an explicit new rule.
    if start.weekday() != pivot.weekday() and "BYDAY" in parts:
        if "," in parts["BYDAY"]:
            raise ValueError("Többnapos heti ismétlődéshez add meg az új szabályt")
        parts["BYDAY"] = ("MO","TU","WE","TH","FR","SA","SU")[start.weekday()]
    if parts.get("FREQ") == "WEEKLY" and int(parts.get("INTERVAL","1")) > 1 and "," in parts.get("BYDAY",""):
        raise ValueError("Többnapos, többhetes szabály kettéválasztásához add meg az új ismétlést")
    return old_rule, ["RRULE:" + validate_recurrence(";".join(f"{k}={v}" for k,v in parts.items()), start)]


def continuation_body(parent, values, start, end, summary, recurrence):
    """Copy writable metadata only; refuse meetings and special resources."""
    if any(parent.get(k) for k in ("attendees","attachments","conferenceData","workingLocationProperties",
                                  "outOfOfficeProperties","focusTimeProperties","birthdayProperties","gadget",
                                  "eventLabelId","eventLabelVersion","source","extendedProperties")):
        raise ValueError("Meghívottakat vagy speciális adatokat tartalmazó sorozat kettéválasztása nem támogatott")
    if parent.get("organizer", {}).get("self") is False:
        raise ValueError("Más szervező sorozata nem választható ketté")
    body = {k: parent[k] for k in ("summary","description","location","colorId","visibility",
                                   "transparency","reminders","guestsCanInviteOthers","guestsCanModify",
                                   "guestsCanSeeOtherGuests") if k in parent}
    body.update(patch_body({"new_start":start.isoformat(), "new_title":summary, **({"new_location":values["new_location"]} if "new_location" in values else {})}, start, end, summary, start.tzinfo if isinstance(start,datetime) else None))
    for k in ("start","end"):
        if "dateTime" in body[k]:
            body[k]["timeZone"] = parent[k].get("timeZone") or parent["start"]["timeZone"]
    body.update(id=uuid4().hex, recurrence=recurrence)
    return body


async def refresh_result(entity):
    try:
        await entity.coordinator.async_refresh()
        return bool(entity.coordinator.last_update_success)
    except Exception:
        return False


def recurrence_signature(rules, start):
    """Normalize only the supported RRULE subset and equivalent defaults."""
    if not isinstance(rules, list) or len(rules) != 1 or not rules[0].upper().startswith("RRULE:"):
        raise ValueError("Nem támogatott ismétlődési válasz")
    parsed = dict(p.split("=", 1) for p in provider_rule(rules[0][6:], start).split(";"))
    parsed.setdefault("INTERVAL", "1")
    if parsed["FREQ"] == "WEEKLY":
        parsed.setdefault("BYDAY", ("MO","TU","WE","TH","FR","SA","SU")[start.weekday()])
    return {k: ",".join(sorted(v.split(","))) for k, v in parsed.items()}


def same_recurrence(actual, expected, start):
    if actual == expected:
        return True
    try:
        return recurrence_signature(actual, start) == recurrence_signature(expected, start)
    except (ValueError, TypeError, AttributeError):
        return False


async def verify_trimmed_series(request, parent_url, item, parent, old_rule, slots):
    """Prove the old series has exactly its retained occurrences; no writes."""
    base = _local_bound(parent, "start")
    if (item.get("id") != parent["id"] or item.get("iCalUID") != parent["iCalUID"]
            or item.get("status") == "cancelled" or item.get("summary", "") != parent.get("summary", "")
            or _local_bound(item, "start") != base or _local_bound(item, "end") != _local_bound(parent, "end")):
        raise ValueError("A régi sorozat azonossága eltér")
    if same_recurrence(item.get("recurrence"), old_rule, base):
        return
    actual = recurrence_signature(item.get("recurrence"), base)
    expected = recurrence_signature(old_rule, base)
    if not ("COUNT" in actual or "UNTIL" in actual):
        raise ValueError("A régi sorozat nem véges")
    if "COUNT" in actual and int(actual["COUNT"]) != len(slots):
        raise ValueError("A régi sorozat darabszáma eltér")
    if {k:v for k,v in actual.items() if k not in ("COUNT", "UNTIL")} != {k:v for k,v in expected.items() if k not in ("COUNT", "UNTIL")}:
        raise ValueError("A régi sorozat szabálya eltér")
    found = set()
    params = {"showDeleted":"true", "maxResults":2500}
    for _ in range(10):
        page = await request("GET", parent_url + "/instances", params=dict(params))
        for occurrence in page.get("items", []):
            original = _bound(occurrence.get("originalStartTime", {}))
            if (occurrence.get("recurringEventId") != parent["id"] or original not in slots
                    or occurrence.get("status") == "cancelled" or _bound(occurrence["start"]) != original
                    or original in found):
                raise ValueError("A régi sorozat alkalmai eltérnek")
            found.add(original)
        token = page.get("nextPageToken")
        if not token:
            if found != slots:
                raise ValueError("A régi sorozat alkalmai hiányosak")
            return
        params["pageToken"] = token
    raise ValueError("A régi sorozat ellenőrzése nem teljes")


async def split_google_series(request, url, entity, parent, instance, event, values, start, end, summary, now):
    """Create the continuation first, then trim the original, never retry unknown writes."""
    pivot = _bound(instance["originalStartTime"])
    base = _local_bound(parent, "start")
    if pivot != event.start or pivot <= base:
        raise ValueError("A kettéválasztáshoz eredeti, nem első alkalom szükséges")
    if (pivot < now if isinstance(pivot, datetime) else pivot < now.date()):
        raise ValueError("A kettéválasztás kezdete nem lehet múltbeli")
    if isinstance(start, datetime):
        start = start.astimezone(base.tzinfo)
        end = end.astimezone(base.tzinfo)
    cutoff = pivot if isinstance(pivot, datetime) else datetime.combine(pivot, time.min, now.tzinfo)
    params = {"timeMax": cutoff.isoformat(), "showDeleted":"true", "maxResults":2500}
    slots = set()
    for _ in range(10):
        page = await request("GET", url + "/" + quote(parent["id"], safe="") + "/instances", params=dict(params))
        for occurrence in page.get("items", []):
            original = _bound(occurrence.get("originalStartTime", {}))
            if (occurrence.get("recurringEventId") != parent["id"] or original >= pivot
                    or occurrence.get("status") == "cancelled" or _bound(occurrence["start"]) != original
                    or original in slots):
                raise ValueError("A korábbi alkalmak nem ellenőrizhetők")
            slots.add(original)
        token = page.get("nextPageToken")
        if not token:
            break
        params["pageToken"] = token
    else:
        raise ValueError("A korábbi alkalmak lekérdezése nem teljes")
    if not slots or base not in slots:
        raise ValueError("A sorozat korábbi része nem azonosítható")
    if values.get("action") != "delete" and start <= max(slots):
        raise ValueError("Az új sorozat kezdete ütközik a megtartandó korábbi alkalmakkal")
    old_rule, new_rule = split_rules(parent, pivot, len(slots), values, start)
    parent_url = url + "/" + quote(parent["id"], safe="")
    from .calendar_mutation import reserve_calendar_write
    new_id = None
    if new_rule is not None:
        body = continuation_body(parent, values, start, end, summary, new_rule)
        new_id = body["id"]
        reserve_calendar_write()
        def verify_created(created):
            if (created.get("id") != new_id or created.get("status") == "cancelled"
                    or _bound(created["start"]) != start or _bound(created["end"]) != end
                    or created.get("summary", "") != summary
                    or not same_recurrence(created.get("recurrence"), new_rule, start)):
                raise ValueError("A létrehozás visszaigazolása eltér")
        try:
            verify_created(await request("POST", url, json=body))
        except Exception as exc:
            _LOGGER.warning("Calendar split: continuation POST unverified (%s); reading exact ID", type(exc).__name__)
            try:
                verify_created(await request("GET", url + "/" + quote(new_id, safe="")))
            except Exception:
                await refresh_result(entity)
                raise ValueError("Az új sorozat létrehozása nem igazolt. Az eredeti változatlan; ellenőrizd az esetleges új sorozatot, ne ismételd meg automatikusan.") from None
    if new_id is None:
        reserve_calendar_write()
    try:
        trimmed = await request("PATCH", parent_url, headers={"If-Match":parent["etag"]}, json={"recurrence":old_rule})
        if (trimmed.get("id") != parent["id"] or trimmed.get("status") == "cancelled"
                or not same_recurrence(trimmed.get("recurrence"), old_rule, base)):
            raise ValueError("A lezárás visszaigazolása eltér")
    except Exception as exc:
        _LOGGER.warning("Calendar split: trim PATCH unverified (%s); reading exact parent", type(exc).__name__)
        try:
            current = await request("GET", parent_url)
            await verify_trimmed_series(request, parent_url, current, parent, old_rule, slots)
        except Exception:
            await refresh_result(entity)
            if new_id:
                raise ValueError("Részleges művelet: az új sorozat létrejött, a régi lezárása nem igazolt. Lehetnek duplikációk; ellenőrizd a naptárt, ne ismételd meg.") from None
            raise ValueError("A jövőbeli alkalmak törlése nem igazolt; ellenőrizd a naptárt.") from None
    synced = await refresh_result(entity)
    return {"status":"deleted" if new_id is None else "updated", "scope":"following",
            "title":summary, "start":start.isoformat(), "end":end.isoformat(),
            "provider":"google", "ha_sync_confirmed":synced,
            "original_series_id":parent["id"], "new_series_id":new_id}


def _google_request(hass, auth):
    from aiohttp import ClientTimeout
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    session = async_get_clientsession(hass)
    async def request(method, address, **kwargs):
        headers = {"Authorization": "Bearer " + await auth.async_get_access_token(),
                   **kwargs.pop("headers", {})}
        async with session.request(method, address, headers=headers,
                                   timeout=ClientTimeout(total=20), allow_redirects=False, **kwargs) as response:
            if response.status == 412:
                _LOGGER.warning("Calendar Google %s: HTTP 412", method)
                raise ValueError("Az esemény időközben megváltozott; kérdezd le újra")
            if method == "DELETE":
                if response.status == 204:
                    return None
                raise ValueError(f"A Google Naptár nem igazolta a törlést (HTTP {response.status})")
            if response.status != 200 and not (method == "POST" and response.status == 201):
                _LOGGER.warning("Calendar Google %s: HTTP %s", method, response.status)
                raise ValueError(f"A Google Naptár nem igazolta a műveletet (HTTP {response.status})")
            return await response.json()
    return request


async def move_google_event(hass, origin, destination, source_name, target_name, event, runtime=None):
    """Use one native Google move and verify the source and destination by UID."""
    from .calendar_mutation import reserve_calendar_write

    source, auth, calendar_id = origin
    target, _, destination_id = destination
    request = _google_request(hass, auth)
    origin_url, target_url = (_BASE + quote(key, safe="") + "/events"
                              for key in (calendar_id, destination_id))

    async def matching(url):
        page = await request("GET", url, params={"iCalUID": event.uid, "showDeleted": "false", "maxResults": 2})
        items = page.get("items")
        if page.get("nextPageToken") or not isinstance(items, list):
            raise ValueError("A Google-esemény ellenőrzése nem teljes.")
        return [row for row in items if row.get("status") != "cancelled"]

    before, existing = await asyncio.gather(matching(origin_url), matching(target_url))
    if len(before) != 1:
        raise ValueError("A forrásnaptár eseménye nem egyértelmű.")
    item = match_google_event(before, event)
    if existing:
        raise ValueError("A cél naptárban már szerepel ez az eseményazonosító.")
    if item.get("organizer", {}).get("self") is False:
        raise ValueError("Csak a forrásnaptár által szervezett esemény helyezhető át.")
    metadata = _move_metadata(item)
    backup = None
    if not metadata["reminders"]["useDefault"] or any(metadata["extendedProperties"].values()):
        backup = await _save_move_metadata(hass, calendar_id, item["id"], destination_id, metadata)
    async with AsyncExitStack() as stack:
        finish = await stack.enter_async_context(runtime.overlay.prepare_move(
            source_name, target_name, event.uid, event.summary, event.start)) if runtime else None
        reserve_calendar_write()
        await request("POST", origin_url + "/" + quote(item["id"], safe="") + "/move",
                      params={"destination": destination_id, "sendUpdates": "none"},
                      headers={"If-Match": item["etag"]})
        remaining, moved = await asyncio.gather(matching(origin_url), matching(target_url))
        if remaining or len(moved) != 1:
            raise ValueError("A naptárközi áthelyezés teljes eredménye nem igazolható. Nem ismételtem meg.")
        after = match_google_event(moved, event)
        fields = ("description", "location", "attachments", "conferenceData",
                  "colorId", "visibility", "transparency", "guestsCanInviteOthers", "guestsCanModify",
                  "guestsCanSeeOtherGuests")
        def guests(row):
            return [{k: v for k, v in guest.items() if k not in ("self", "organizer")}
                    for guest in row.get("attendees", [])]
        def contents_match(candidate):
            return all(item.get(key) == candidate.get(key) for key in fields) and guests(item) == guests(candidate)

        if not contents_match(after):
            raise ValueError("A naptárközi áthelyezés teljes eredménye nem igazolható. Nem ismételtem meg.")
        differences = _move_metadata_patch(metadata, _move_metadata(after))
        if differences:
            await request("PATCH", target_url + "/" + quote(after["id"], safe=""),
                          params={"sendUpdates": "none"}, headers={"If-Match": after["etag"]}, json=differences)
            readback = await matching(target_url)
            verified = match_google_event(readback, event)
            if len(readback) != 1 or not contents_match(verified) or _move_metadata(verified) != metadata:
                raise ValueError("Az áthelyezett esemény emlékeztetői vagy kiterjesztett adatai nem igazolhatók.")
        if finish:
            await finish()
        if backup:
            await backup.async_remove()
    synced = await asyncio.gather(refresh_result(source), refresh_result(target))
    reference = {}
    if runtime:
        from .agenda.overlay import calendar_reference
        reference = {"agenda_event_id": calendar_reference(hass, target_name, event.uid)}
    return {"status": "moved", "provider": "google", "verified_write": True, "calendar": target_name,
            "source_calendar": source_name, "title": event.summary, "start": event.start.isoformat(),
            "end": event.end.isoformat(), "event_uid": event.uid, "observed_start": event.start.isoformat(),
            "ha_sync_confirmed": all(synced), **reference}


def _move_metadata(event):
    reminders = event.get("reminders") or {}
    properties = event.get("extendedProperties") or {}
    use_default = reminders.get("useDefault", True)
    return {"reminders": {"useDefault": use_default,
                          **({} if use_default else {"overrides": reminders.get("overrides", [])})},
            "extendedProperties": {kind: properties.get(kind, {}) for kind in ("private", "shared")}}


def _move_metadata_patch(expected, current):
    patch = {}
    if expected["reminders"] != current["reminders"]:
        patch["reminders"] = expected["reminders"]
    for kind, properties in expected["extendedProperties"].items():
        existing = current["extendedProperties"][kind]
        if properties != existing:
            patch.setdefault("extendedProperties", {})[kind] = {
                **{key: None for key in existing.keys() - properties.keys()}, **properties}
    return patch


async def _save_move_metadata(hass, source_id, event_id, destination_id, metadata):
    """Keep the original provider-specific fields through interruption or a failed repair."""
    from homeassistant.helpers.storage import Store

    digest = sha256((source_id + "\0" + event_id).encode()).hexdigest()
    store = Store(hass, 1, "nabu_recall_move_" + digest, private=True, atomic_writes=True)
    record = {"source_calendar": source_id, "source_event": event_id,
              "destination_calendar": destination_id, "original_fields": metadata}
    saved = await store.async_load()
    if saved is not None and saved != record:
        raise ValueError("Ehhez az eseményhez eltérő, korábbi áthelyezési mentés tartozik.")
    if saved is None:
        await store.async_save(record)
    return store


async def delete_confirmed_series(hass, target, pending):
    """Re-read the exact parent and use the original ETag for one conditional delete."""
    from .calendar_mutation import reserve_calendar_write, ensure_calendar_write_allowed
    entity, auth, calendar_id = target
    ensure_calendar_write_allowed("delete")
    if calendar_id != pending["calendar_id"]:
        raise ValueError("A naptár időközben megváltozott; kérd újra a törlést.")
    request = _google_request(hass, auth)
    url = _BASE + quote(calendar_id, safe="") + "/events/" + quote(pending["parent_id"], safe="")
    item = await request("GET", url)
    if (item.get("id") != pending["parent_id"] or item.get("etag") != pending["etag"]
            or item.get("iCalUID") != pending["uid"] or item.get("summary") != pending["summary"]
            or not item.get("recurrence") or item.get("recurringEventId")
            or item.get("status") == "cancelled" or item.get("locked")
            or item.get("eventType", "default") != "default"):
        raise ValueError("A sorozat időközben megváltozott; kérd újra a törlést.")
    reserve_calendar_write()
    await request("DELETE", url, headers={"If-Match": pending["etag"]})
    return {"status": "deleted", "scope": "series", "title": item["summary"],
            "provider": "google", "ha_sync_confirmed": await refresh_result(entity)}


async def patch_google_event(hass, target, event, values, start, end, summary, now):
    from .calendar_mutation import reserve_calendar_write
    entity, auth, calendar_id = target
    recurring = bool(event.recurrence_id)
    if event.rrule and not recurring:
        raise ValueError("Hiányzik az egyedi előfordulás azonosítója")
    scope = values.get("scope", "single")
    if scope not in ("single", "series", "following"):
        raise ValueError("Érvénytelen hatókör")
    if scope in ("series", "following") and not recurring:
        raise ValueError("A kiválasztott esemény nem ismétlődő sorozat")
    url = _BASE + quote(calendar_id, safe="") + "/events"
    request = _google_request(hass, auth)
    if recurring:
        # HA Google calendar maps CalendarEvent.recurrence_id to Google event.id,
        # not to a timestamp (HA core 2026.11.0 google/calendar.py).
        # Resolve the stable instance ID directly, including moved exceptions.
        item = await request("GET", url + "/" + quote(event.recurrence_id, safe=""))
        item = match_google_event([item], event, allow_instance=True)
    else:
        items = []
        params = {"iCalUID": event.uid, "showDeleted": "false", "maxResults": 250}
        for _ in range(10):
            page = await request("GET", url, params=params)
            items.extend(page.get("items", []))
            token = page.get("nextPageToken")
            if not token:
                break
            params["pageToken"] = token
        else:
            raise ValueError("A Google-esemény keresése nem teljes")
        item = match_google_event(items, event)
    expected_recurrence = None
    following_day = None
    if scope in ("series", "following"):
        parent_id = item["recurringEventId"]
        parent = await request("GET", url + "/" + quote(parent_id, safe=""))
        if (parent.get("id") != parent_id or parent.get("iCalUID") != event.uid
                or not parent.get("recurrence") or parent.get("recurringEventId")
                or parent.get("status") == "cancelled" or parent.get("locked")
                or parent.get("eventType", "default") != "default" or not parent.get("etag")
                or parent.get("summary", "") != event.summary):
            raise ValueError("A sorozat szülőeseménye nem azonosítható egyértelműen")
        instance = item
        item = parent
        structural = scope == "following" or any(k in values for k in ("new_start", "new_end", "new_rrule"))
        if structural:
            if parent.get("attendees") or parent.get("organizer", {}).get("self") is False:
                raise ValueError("Meghívottakat vagy más szervezőt tartalmazó sorozat időzítése nem módosítható automatikusan")
            # The Google list API returns exceptions without expanding the series.
            # Do not silently discard moved/cancelled instances during structural edits.
            params = {"iCalUID": event.uid, "showDeleted": "true", "singleEvents": "false", "maxResults": 2500}
            for _ in range(10):
                page = await request("GET", url, params=dict(params))
                if any(e.get("recurringEventId") == parent_id for e in page.get("items", [])):
                    raise ValueError("A sorozat egyedileg módosított vagy törölt alkalmakat tartalmaz; az átütemezés nem biztonságos")
                token = page.get("nextPageToken")
                if not token:
                    break
                params["pageToken"] = token
            else:
                raise ValueError("A sorozat kivételeinek ellenőrzése nem teljes")
            if _bound(instance["originalStartTime"]) != event.start:
                raise ValueError("Az átütemezéshez változatlan eredeti alkalom szükséges")
            if scope == "following":
                pivot = _bound(instance["originalStartTime"])
                base = _local_bound(parent, "start")
                if pivot < base or (pivot < now if isinstance(pivot, datetime) else pivot < now.date()):
                    raise ValueError("A kettéválasztás kezdete nem lehet múltbeli vagy a sorozat előtti")
                if pivot > base:
                    return await split_google_series(request, url, entity, parent, instance, event, values, start, end, summary, now)
                # Following from the first original slot is the entire selected parent.
                following_day = pivot.astimezone(now.tzinfo).date() if isinstance(pivot, datetime) else pivot
                scope = "series"
            start, end = series_update_bounds(parent, event, values, start, end)
            expected_recurrence = (series_rule(parent, values, start)
                if any(k in values for k in ("new_start", "new_end", "new_rrule")) else parent["recurrence"])
        else:
            start, end = _bound(item["start"]), _bound(item["end"])
            expected_recurrence = item.get("recurrence")
        summary = values["new_title"].strip() if "new_title" in values else item.get("summary", "")
    if values.get("action") == "delete":
        if scope == "series":
            from .calendar_mutation import require_series_delete_confirmation
            require_series_delete_confirmation(hass, calendar_id, item, getattr(entity, "entity_id", None),
                                               from_day=following_day)
        reserve_calendar_write()
        await request("DELETE", url + "/" + quote(item["id"], safe=""),
                      headers={"If-Match": item["etag"]})
        try:
            await entity.coordinator.async_refresh()
            synced = bool(entity.coordinator.last_update_success)
        except Exception:
            synced = False
        return {"status": "deleted", "scope": scope, "title": item.get("summary", ""),
                "start": start.isoformat(), "provider": "google", "ha_sync_confirmed": synced}
    type_changed = isinstance(_bound(item["start"]), datetime) != isinstance(start, datetime)
    body = patch_body(values, start, end, summary, now.tzinfo, type_changed=type_changed)
    if scope == "series" and expected_recurrence != item.get("recurrence"):
        body["recurrence"] = expected_recurrence
    for key in ("start", "end"):
        if key in body and "dateTime" in body[key] and item[key].get("date"):
            body[key]["date"] = None
        if key in body and "dateTime" in body[key] and item[key].get("timeZone"):
            body[key]["timeZone"] = item[key]["timeZone"]
        if key in body and "date" in body[key] and item[key].get("dateTime"):
            body[key]["dateTime"] = None
            if item[key].get("timeZone"):
                body[key]["timeZone"] = None
    if not body:
        raise ValueError("Hiányzik a módosítandó mező")
    reserve_calendar_write()
    updated = await request("PATCH", url + "/" + quote(item["id"], safe=""),
                            headers={"If-Match": item["etag"]}, json=body)
    if (updated.get("id") != item["id"] or updated.get("status") == "cancelled"
            or any(updated[k].get("date") and updated[k].get("dateTime") for k in ("start", "end"))
            or _bound(updated["start"]) != start or _bound(updated["end"]) != end
            or updated.get("summary", "") != summary
            or (scope == "series" and not same_recurrence(updated.get("recurrence"), expected_recurrence, start))
            or (recurring and scope == "single" and (updated.get("recurringEventId") != item.get("recurringEventId")
                or _bound(updated.get("originalStartTime", {})) != _bound(item["originalStartTime"])))
            or ("location" in body and updated.get("location", "") != body["location"])):
        raise ValueError("A Google válasza nem igazolja pontosan a kért módosítást")
    # Keep HA's existing cache in sync; never retry the write if refresh fails.
    try:
        await entity.coordinator.async_refresh()
        synced = bool(entity.coordinator.last_update_success)
    except Exception:
        synced = False
    return {"status": "updated", "scope": scope, "title": summary, "start": start.isoformat(),
            "end": end.isoformat(), "provider": "google",
            "ha_sync_confirmed": synced}


async def create_google_event(hass, target, title, start, end, *, location=""):
    """One single-event insert, with exact-ID readback on uncertain outcome."""
    from aiohttp import ClientTimeout
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    from .calendar_mutation import reserve_calendar_write
    entity, auth, calendar_id = target
    event_id = uuid4().hex
    url = _BASE + quote(calendar_id, safe="") + "/events"
    def bound(value):
        return {"dateTime": value.isoformat()} if isinstance(value, datetime) else {"date": value.isoformat()}
    body = {"id": event_id, "summary": title, "start": bound(start), "end": bound(end)}
    if location:
        body["location"] = location
    session = async_get_clientsession(hass)
    async def request(method, address, **kwargs):
        headers = {"Authorization": "Bearer " + await auth.async_get_access_token()}
        async with session.request(method, address, headers=headers,
                timeout=ClientTimeout(total=20), allow_redirects=False, **kwargs) as response:
            if response.status not in (200, 201):
                raise ValueError("A Google Naptár nem igazolta a létrehozást")
            return await response.json()
    def verify(item):
        if (item.get("id") != event_id or item.get("summary") != title
                or item.get("status") != "confirmed" or item.get("recurrence")
                or item.get("recurringEventId") or item.get("eventType", "default") != "default"
                or _bound(item["start"]) != start or _bound(item["end"]) != end
                or (location and item.get("location") != location)):
            raise ValueError("A létrehozás visszaigazolása eltér")
    reserve_calendar_write()
    recovered = False
    try:
        saved = await request("POST", url, json=body)
        verify(saved)
    except Exception:
        try:
            saved = await request("GET", url + "/" + quote(event_id, safe=""))
            verify(saved)
            recovered = True
        except Exception:
            await refresh_result(entity)
            raise ValueError("A létrehozás nem igazolt; ellenőrizd a naptárt, ne ismételd meg automatikusan.") from None
    synced = await refresh_result(entity)
    return {"status": "created", "provider": "google", "event_id": event_id,
            "recovered_by_readback": recovered, "ha_sync_confirmed": synced,
            **({"event_uid": saved["iCalUID"]} if saved.get("iCalUID") else {})}
