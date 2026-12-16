"""Shared calendar execution engine. No AI or tool schema dependencies."""
from contextlib import AsyncExitStack
import asyncio
import re
from datetime import datetime, time, timedelta
from homeassistant.components.homeassistant import async_should_expose
from homeassistant.components.calendar.const import CalendarEntityFeature, DATA_COMPONENT
from homeassistant.helpers import entity_registry as er, intent
from homeassistant.util import dt as dt_util
from .calendar_logic import event_bounds, event_overlaps, present_event, query_window, resolve_day
from .calendar_ranges import all_day_bounds, title_matches, iso_day, normalize_title
from .calendar_mutation import (edit_event, ensure_calendar_write_allowed, reserve_calendar_write,
    calendar_write_lock, validate_recurrence, recurrence_requested, calendar_user_text,
    find_event_candidates, select_event_candidate, event_identity, block_calendar_write,
    validate_calendar_dates, validate_requested_recurrence, calendar_turn)
from .google_calendar import create_google_event

def available_calendars(hass, llm_context, default_id):
    """Explicitly configured default plus calendars exposed to this assistant."""
    registry = er.async_get(hass)
    calendars = {}
    for state in hass.states.async_all("calendar"):
        eid = state.entity_id
        if eid != default_id and not async_should_expose(hass, llm_context.assistant, eid):
            continue
        aliases = intent.async_get_entity_aliases(hass, registry.async_get(eid), state=state)
        calendars[eid] = {"name": state.name, "aliases": sorted(set(aliases)),
                          "available": state.state not in ("unknown", "unavailable"),
                          "writable": bool(state.attributes.get("supported_features", 0)
                                           & CalendarEntityFeature.CREATE_EVENT),
                          "deletable": bool(state.attributes.get("supported_features", 0) & CalendarEntityFeature.DELETE_EVENT),
                          "updatable": bool(state.attributes.get("supported_features", 0) & CalendarEntityFeature.UPDATE_EVENT)}
    return calendars


def select_calendar(calendars, target):
    """Resolve an exact ID, name or alias; never guess an ambiguous target."""
    if not isinstance(target, str) or not target.strip():
        raise ValueError("Hiányzó naptárnév")
    target = target.strip()
    if target in calendars:
        return target
    matches = [eid for eid, info in calendars.items()
               if target.casefold() in {v.casefold() for v in [info["name"], *info["aliases"]]}]
    if len(matches) != 1:
        raise ValueError("A naptár nem található vagy nem egyértelmű")
    return matches[0]


def explicitly_named_calendar(calendars, utterance):
    """Match configured names immediately attached to the calendar noun.

    A name inside an event's quoted title is not a destination. An omitted
    tool argument must not silently override an explicit calendar name.
    """
    if not isinstance(utterance, str) or not utterance.strip():
        return None
    text = normalize_title(utterance)
    quoted = list(re.finditer(r'"([^"]*)"|„([^”]*)”|“([^”]*)”|«([^»]*)»', text))
    plain = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text)
    found = set()
    destination = r"\s+(?:nevu\s+)?naptar(?:ba|ban|bol|hoz|nal|ra|on)?\b"
    for eid, info in calendars.items():
        labels = {normalize_title(v) for v in (eid, info["name"], *info["aliases"]) if v}
        for label in labels:
            if re.search(r"(?<!\w)" + re.escape(label) + destination, plain):
                found.add(eid)
            for match in quoted:
                value = next((v for v in match.groups() if v is not None), "")
                if value.strip() == label and re.match(destination, text[match.end():]):
                    found.add(eid)
    if len(found) > 1:
        raise ValueError("Több naptárat neveztél meg. Melyiket használjam?")
    return next(iter(found)) if found else None


def event_sort_key(event, tz):
    value = datetime.fromisoformat(event["start"])
    return value.replace(tzinfo=tz) if value.tzinfo is None else value


async def read_calendars(hass, llm_context, ids, start, end):
    """One service call normally; isolate provider failures only on exception."""
    async def read(targets):
        return await hass.services.async_call(
            "calendar", "get_events",
            {"entity_id": targets[0] if len(targets) == 1 else targets,
             "start_date_time": start.isoformat(), "end_date_time": end.isoformat()},
            blocking=True, return_response=True, context=llm_context.context)
    try:
        result = await read(ids)
    except Exception:
        if len(ids) == 1:
            raise
        import asyncio
        parts = await asyncio.gather(*(read([eid]) for eid in ids), return_exceptions=True)
        result = {}
        for eid, part in zip(ids, parts):
            if isinstance(part, dict) and eid in part:
                result[eid] = part[eid]
    return result if isinstance(result, dict) else {}


async def check_control(hass, context, target):
    user_id = getattr(context, "user_id", None)
    if user_id:
        from homeassistant.auth.permissions.const import POLICY_CONTROL
        user = await hass.auth.async_get_user(user_id)
        if user is None or not user.permissions.check_entity(target, POLICY_CONTROL):
            raise ValueError("Nincs jogosultság a naptár módosítására")


class CalendarEngine:
    def __init__(self, hass, llm_context, default_id, google_enabled, google_resolver):
        self.hass = hass
        self.context = llm_context
        self.default_id = default_id
        self.google_enabled = google_enabled
        self.google_resolver = google_resolver

    def calendars(self):
        return available_calendars(self.hass, self.context, self.default_id)

    async def edit(self, values):
        hass = self.hass
        ensure_calendar_write_allowed(values["action"])
        calendars = self.calendars()
        now = dt_util.now()
        values = dict(values)
        date_value = values["date"].casefold().strip()
        date_value = {"mai":"ma", "holnapi":"holnap", "holnaputáni":"holnapután"}.get(date_value, date_value)
        values["date"] = resolve_day(date_value, now).isoformat()
        validate_calendar_dates(values["action"], now, iso_day(values["date"]))
        named = explicitly_named_calendar(calendars, calendar_user_text.get())
        if "calendar" in values or named:
            target = select_calendar(calendars, values["calendar"]) if "calendar" in values else named
            if named and target != named:
                raise ValueError("A kiválasztott naptár eltér a kérésben megnevezettől.")
            async with calendar_write_lock(hass, target):
                return await self._edit_target(target, calendars, values, now)
        try:
            return await self._auto_edit(calendars, values, now)
        except Exception:
            # Never let an AI turn an ambiguous cross-calendar search into a
            # narrower destructive retry. The user must clarify in a new turn.
            block_calendar_write()
            raise

    async def _auto_edit(self, calendars, values, now):
        hass = self.hass
        # Auto-selection is deliberately fail-closed. A missing calendar is not
        # evidence that a different calendar contains the intended event.
        title = normalize_title(values["title"])
        utterance = normalize_title(calendar_user_text.get() or "")
        if not title or title not in utterance:
            raise ValueError("Az esemény neve nem azonosítható a kérésben")
        if not calendars or any(not info["available"] for info in calendars.values()):
            raise ValueError("Nem minden naptár elérhető; nevezd meg a cél naptárat")
        day = iso_day(values["date"])
        start = datetime.combine(day, time.min, now.tzinfo)
        end = start + timedelta(days=1)
        component = hass.data.get(DATA_COMPONENT)
        if component is None:
            raise ValueError("A naptárak nem elérhetők")
        user_id = getattr(self.context.context, "user_id", None)
        if user_id:
            from homeassistant.auth.permissions.const import POLICY_READ
            user = await hass.auth.async_get_user(user_id)
            if user is None or any(not user.permissions.check_entity(eid, POLICY_READ) for eid in calendars):
                raise ValueError("Nem minden naptár olvasható; nevezd meg a cél naptárat")
        async with AsyncExitStack() as locks:
            for eid in sorted(calendars):
                await locks.enter_async_context(calendar_write_lock(hass, eid))
            candidates = []
            async def read_one(eid):
                entity = component.get_entity(eid)
                if entity is None:
                    raise ValueError("Nem minden naptár ellenőrizhető; nevezd meg a cél naptárat")
                events = await entity.async_get_events(hass, start, end)
                return [(eid, event) for event in find_event_candidates(events, values, now)]
            parts = await asyncio.gather(*(read_one(eid) for eid in sorted(calendars)), return_exceptions=True)
            if any(isinstance(part, BaseException) for part in parts):
                raise ValueError("Nem minden naptár ellenőrizhető; nevezd meg a cél naptárat")
            for part in parts:
                candidates.extend(part)
            chosen = select_event_candidate([event for _, event in candidates], values, now)
            target = next(eid for eid, event in candidates if event is chosen)
            return await self._edit_target(target, calendars, values, now, event_identity(chosen))

    async def _edit_target(self, target, calendars, values, now, expected=None):
        hass = self.hass
        if not calendars[target]["available"]:
            raise ValueError("A naptár nem támogatja a kért műveletet")
        await check_control(hass, self.context.context, target)
        entity = hass.data[DATA_COMPONENT].get_entity(target)
        if entity is None:
            raise ValueError("A naptár nem elérhető")
        feature = CalendarEntityFeature.DELETE_EVENT if values["action"] == "delete" else CalendarEntityFeature.UPDATE_EVENT
        google = self.google_resolver(hass, target, self.google_enabled)
        if not entity.supported_features & feature and google is None:
            raise ValueError("A naptár nem támogatja a kért műveletet")
        turn = calendar_turn.get()
        if (turn is not None and turn.get("semantic_calendar_action") == "delete"
                and values["action"] == "delete" and values.get("scope") == "series"
                and google is not None and "series_confirmation_expected" not in turn):
            # Record resolved date/HA calendar only after normal target and
            # permission checks. The provider parent/ETag is added later.
            turn["series_confirmation_candidate"] = {
                "values": {**values, "calendar": target},
                "assistant": self.context.assistant,
                "calendar_name": calendars[target]["name"],
                "original": calendar_user_text.get(),
            }
        result = await edit_event(hass, entity, values, now, google=google, expected_identity=expected)
        return {**result, "calendar": target}

    async def query(self, values):
        hass, llm_context = self.hass, self.context
        period = values["period"]
        calendars = self.calendars()
        if period == "calendars":
            return {"calendars": calendars, "default_calendar": self.default_id}
        target = values.get("calendar")
        requested = [select_calendar(calendars, target)] if target is not None else sorted(calendars)
        ids = [eid for eid in requested if calendars[eid]["available"]]
        failed = [eid for eid in requested if eid not in ids]
        if not ids:
            raise ValueError("Nincs elérhető naptár a lekérdezéshez")
        title = values.get("title")
        if period == "upcoming" and title:
            period = "search"
        if (title is not None and not title.strip()) or (period == "search" and not title):
            raise ValueError("Hiányzó eseménynév a kereséshez")
        now = dt_util.now()
        end_date = None
        if period == "range":
            from .calendar_ranges import iso_day
            last_day = values.get("last_day_inclusive")
            if not last_day:
                raise ValueError("Hiányzik az utolsó kért nap")
            end_date = (iso_day(last_day) + timedelta(days=1)).isoformat()
        elif "last_day_inclusive" in values:
            raise ValueError("Érvénytelen dátumtartomány")
        start, end = query_window(period, now, values.get("date"),
                                  values.get("start_date"), end_date)
        result = await read_calendars(hass, llm_context, ids, start, end)
        events = []
        for eid in ids:
            payload = result.get(eid)
            if not isinstance(payload, dict) or not isinstance(payload.get("events"), list):
                failed.append(eid)
                continue
            for event in payload["events"]:
                if not isinstance(event, dict) or not event_overlaps(event, start, end):
                    continue
                if title is not None and not title_matches(event, title):
                    continue
                if period == "next" and not event_overlaps(event, now, end):
                    continue
                events.append((event, eid))
        if len(failed) == len(requested):
            raise ValueError("Egyik kért naptár sem adott ellenőrizhető választ")
        events.sort(key=lambda pair: event_sort_key(pair[0], start.tzinfo))
        if period == "next":
            events = events[:1]
        return {
            "title_filter": title, "title_filter_is_literal": True,
            "calendar": requested[0] if len(requested) == 1 else "all",
            "calendars_queried": [eid for eid in requested if eid not in failed],
            "calendars_failed": failed,
            "range_start": start.isoformat(), "range_end": end.isoformat(), "period": period,
            "events": [{**present_event(event), "calendar": eid,
                        "calendar_name": calendars[eid]["name"]} for event, eid in events],
            "event_count": len(events),
        }

    async def create(self, values):
        hass, llm_context = self.hass, self.context
        ensure_calendar_write_allowed("create")
        title = values["title"].strip()
        if not title:
            raise ValueError("Hiányzó eseménynév")
        now = dt_util.now()
        all_day = values.get("all_day", False)
        calendars = self.calendars()
        utterance = calendar_user_text.get()
        named = explicitly_named_calendar(calendars, utterance)
        target = select_calendar(calendars, values["calendar"]) if "calendar" in values else named or self.default_id
        if named and target != named:
            raise ValueError("A kiválasztott naptár eltér a kérésben megnevezettől.")
        info = calendars.get(target)
        if "calendar" in values and target != self.default_id and utterance and info:
            # Never inherit an arbitrary non-default target from conversation history.
            labels = [target, info["name"], *info["aliases"]]
            text = normalize_title(utterance)
            if not any(label and re.search(r"(?<!\w)" + re.escape(normalize_title(label)) + r"(?!\w)", text) for label in labels):
                raise ValueError("A cél naptár nem szerepel a jelenlegi kérésben. Naptár megnevezése nélkül az alapértelmezett naptárt használd.")
        if not target:
            raise ValueError("Nincs alapértelmezett naptár; nevezd meg a cél naptárat")
        if not info or not info["available"] or not info["writable"]:
            raise ValueError("A kért naptár nem elérhető vagy nem írható")
        payload = {"entity_id": target, "summary": title}
        location = values.get("location")
        if location is not None:
            if not isinstance(location, str) or not 0 < len(location.strip()) <= 300:
                raise ValueError("Érvényes, legfeljebb 300 karakteres helyszín szükséges")
            location = location.strip()
            payload["location"] = location
        if all_day:
            if any(k in values for k in ("start_hour", "start_minute", "end_hour", "end_minute", "duration_minutes")):
                raise ValueError("Egész napos eseményhez ne adj meg időpontot vagy időtartamot")
            if "end_date" in values:
                raise ValueError("Egész napos eseményhez az utolsó befoglalt napot add meg")
            from .calendar_ranges import iso_day
            last = values.get("last_day_inclusive")
            exclusive = (iso_day(last) + timedelta(days=1)).isoformat() if last is not None else None
            start, end = all_day_bounds(values["date"], exclusive, now, resolve_day)
            payload.update(start_date=start.isoformat(), end_date=end.isoformat())
            actual = {"all_day": True, "date": start.isoformat(),
                      "last_day_inclusive": (end - timedelta(days=1)).isoformat()}
        else:
            if "last_day_inclusive" in values:
                raise ValueError("Az utolsó befoglalt nap csak egész napos eseményhez használható")
            if "start_hour" not in values:
                raise ValueError("Hiányzó kezdési időpont")
            if ("end_date" in values or "end_minute" in values) and "end_hour" not in values:
                raise ValueError("Érvénytelen időzített esemény paraméterei")
            start, end = event_bounds(
                values["date"], values["start_hour"],
                values.get("start_minute", 0), now,
                duration=values.get("duration_minutes"),
                end_hour=values.get("end_hour"),
                end_minute=values.get("end_minute"),
                end_date=values.get("end_date"),
            )
            payload.update(start_date_time=start.isoformat(), end_date_time=end.isoformat())
            actual = {"all_day": False, "start": start.isoformat(), "end": end.isoformat()}
        validate_calendar_dates("create", now, start, end)
        if location is not None:
            actual["location"] = location
        rule = values.get("rrule")
        utterance = calendar_user_text.get()
        if utterance is not None and recurrence_requested(utterance) != (rule is not None):
            raise ValueError("Pontosítsd az ismétlődést; egyetlen esemény vagy sorozat?")
        async with calendar_write_lock(hass, target):
            await check_control(hass, llm_context.context, target)
            google = self.google_resolver(hass, target, self.google_enabled)
            if rule is None and google is not None:
                result = await create_google_event(hass, google, title, start, end,
                                                   **({"location": location} if location is not None else {}))
                return {**result, "calendar": target, "title": title, **actual}
            if rule is not None:
                # Use the same HA native entity interface and validator as the calendar UI.
                from homeassistant.components.calendar import WEBSOCKET_EVENT_SCHEMA
                if google is None:
                    raise ValueError("Az ismétlődő létrehozáshoz Google Naptár bővítés szükséges")
                entity = hass.data[DATA_COMPONENT].get_entity(target)
                rule = validate_recurrence(rule, start)
                validate_requested_recurrence(rule, start, utterance)
                event = WEBSOCKET_EVENT_SCHEMA({"dtstart": start, "dtend": end, "summary": title, "rrule": rule,
                                                **({"location": location} if location is not None else {})})
                entity.async_set_context(llm_context.context)
                reserve_calendar_write()
                await entity.async_create_event(**event)
                actual["rrule"] = rule
            else:
                reserve_calendar_write()
                await hass.services.async_call(
                    "calendar", "create_event", payload,
                    blocking=True, context=llm_context.context,
                )
            if location is not None:
                # A provider may accept create_event but discard location. Do not
                # claim it was saved without a unique matching readback, or retry a write.
                try:
                    from .calendar_mutation import parse_bound
                    start_window = datetime.combine(start.date() if isinstance(start, datetime) else start,
                                                    time.min, now.tzinfo)
                    end_window = start_window + timedelta(days=1)
                    async with asyncio.timeout(15):
                        result = await read_calendars(hass, llm_context, [target], start_window, end_window)
                    matches = [event for event in result.get(target, {}).get("events", [])
                               if isinstance(event, dict) and event.get("summary") == title
                               and parse_bound(event["start"]) == start and parse_bound(event["end"]) == end]
                    if len(matches) != 1 or matches[0].get("location") != location:
                        raise ValueError("Location not confirmed")
                except Exception:
                    raise ValueError("A létrehozási hívás sikerült, de a helyszín mentése nem igazolt; ellenőrizd a naptárt, ne ismételd meg automatikusan.") from None
        return {
            "status": "service_call_succeeded",
            "calendar": target, "title": title, **actual,
            **({"location_verified": True} if location is not None else {}),
        }

