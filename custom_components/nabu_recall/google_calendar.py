"""Opt-in Google Calendar extension; reuse the loaded HA Google OAuth session."""
from datetime import datetime
from urllib.parse import quote

from .calendar_mutation import parse_bound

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


def patch_body(values, start, end, summary, tz):
    """Only fields explicitly requested, plus end when moving start."""
    body = {}
    if "new_title" in values:
        body["summary"] = summary
    if "new_location" in values:
        body["location"] = values["new_location"]
    def bound(value):
        if isinstance(value, datetime):
            return {"dateTime": value.isoformat()}
        return {"date": value.isoformat()}
    if "new_start" in values:
        body["start"] = bound(start)
        body["end"] = bound(end)
    elif "new_end" in values:
        body["end"] = bound(end)
    return body


async def patch_google_event(hass, target, event, values, start, end, summary, now):
    from aiohttp import ClientTimeout
    from homeassistant.helpers.aiohttp_client import async_get_clientsession
    entity, auth, calendar_id = target
    recurring = bool(event.recurrence_id)
    if event.rrule and not recurring:
        raise ValueError("Hiányzik az egyedi előfordulás azonosítója")
    scope = values.get("scope", "single")
    if scope == "series" and not recurring:
        raise ValueError("A kiválasztott esemény nem ismétlődő sorozat")
    url = _BASE + quote(calendar_id, safe="") + "/events"
    session = async_get_clientsession(hass)
    async def request(method, address, **kwargs):
        headers = {"Authorization": "Bearer " + await auth.async_get_access_token(),
                   **kwargs.pop("headers", {})}
        async with session.request(method, address, headers=headers,
                                   timeout=ClientTimeout(total=20), allow_redirects=False, **kwargs) as response:
            if response.status == 412:
                raise ValueError("Az esemény időközben megváltozott; kérdezd le újra")
            if method == "DELETE" and response.status == 204:
                return None
            if response.status != 200:
                raise ValueError("A Google Naptár nem igazolta a műveletet")
            return await response.json()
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
    if scope == "series":
        parent_id = item["recurringEventId"]
        parent = await request("GET", url + "/" + quote(parent_id, safe=""))
        if (parent.get("id") != parent_id or parent.get("iCalUID") != event.uid
                or not parent.get("recurrence") or parent.get("recurringEventId")
                or parent.get("status") == "cancelled" or parent.get("locked")
                or parent.get("eventType", "default") != "default" or not parent.get("etag")
                or parent.get("summary", "") != event.summary):
            raise ValueError("A sorozat szülőeseménye nem azonosítható egyértelműen")
        item = parent
        if "new_start" in values or "new_end" in values:
            raise ValueError("A teljes sorozat időpontjának módosítása még nem támogatott")
        start, end = _bound(item["start"]), _bound(item["end"])
        summary = values.get("new_title", item.get("summary", "")).strip()
    if values.get("action") == "delete":
        if scope == "series":
            from .calendar_mutation import require_series_delete_confirmation
            require_series_delete_confirmation(hass, calendar_id, item)
        await request("DELETE", url + "/" + quote(item["id"], safe=""),
                      headers={"If-Match": item["etag"]})
        try:
            await entity.coordinator.async_refresh()
            synced = bool(entity.coordinator.last_update_success)
        except Exception:
            synced = False
        return {"status": "deleted", "scope": scope, "title": item.get("summary", ""),
                "start": start.isoformat(), "provider": "google", "ha_sync_confirmed": synced}
    body = patch_body(values, start, end, summary, now.tzinfo)
    for key in ("start", "end"):
        if key in body and "dateTime" in body[key] and item[key].get("timeZone"):
            body[key]["timeZone"] = item[key]["timeZone"]
    if not body:
        raise ValueError("Hiányzik a módosítandó mező")
    updated = await request("PATCH", url + "/" + quote(item["id"], safe=""),
                            headers={"If-Match": item["etag"]}, json=body)
    if (updated.get("id") != item["id"] or updated.get("status") == "cancelled"
            or _bound(updated["start"]) != start or _bound(updated["end"]) != end
            or updated.get("summary", "") != summary
            or (scope == "series" and updated.get("recurrence") != item.get("recurrence"))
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
