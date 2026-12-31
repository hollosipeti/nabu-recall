"""Shared calendar execution engine. No AI or tool schema dependencies."""
from contextlib import AsyncExitStack
import asyncio
import re
from datetime import datetime, time, timedelta
from homeassistant.components.homeassistant import async_should_expose
from homeassistant.components.calendar.const import CalendarEntityFeature, DATA_COMPONENT
from homeassistant.helpers import entity_registry as er, intent
from homeassistant.util import dt as dt_util
from .calendar_logic import event_bounds, event_overlaps, present_event, query_window
from .calendar_ranges import all_day_bounds, title_matches, iso_day, normalize_title, home_arrival
from .calendar_mutation import (SeriesConfirmationRequired, edit_event, ensure_calendar_write_allowed, reserve_calendar_write,
    calendar_write_lock, validate_recurrence, calendar_user_text, parse_bound,
    find_event_candidates, select_event_candidate, event_identity, block_calendar_write, calendar_turn)
from .google_calendar import create_google_event, google_target, delete_confirmed_series, move_google_event
from .calendar_draft import create_plan, edit_plan, clear_draft, draft_key, query_target, record_query_targets


class CalendarDuplicateEvent(ValueError):
    """The card requested an event already present with the same details."""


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


def named_calendar(info, entity_id, utterance):
    """Validate a model-proposed calendar against the request, after tool selection."""
    text = normalize_title(re.sub(r'[„"][^”"]+[”"]', "", utterance))
    quoted = normalize_title(utterance)
    for label in (info["name"], *info["aliases"], entity_id):
        name = re.escape(normalize_title(label))
        if name and (re.search(rf"(?<!\w){name}\s+naptar(?:a?ba|ban|hoz|ra)?\b", text)
                     or re.search(rf'[„"]{name}[”"]\s+naptar(?:a?ba|ban|hoz|ra)?\b', quoted)
                     or re.search(rf"(?<!\w)naptar(?:a?ba|ban|hoz|ra)?\s*[:=]\s*{name}(?!\w)", text)
                     or re.fullmatch(rf"(?:a[z]?\s+)?{name}[.!? ]*", text)):
            return True
    return False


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



def agenda_reference(hass, calendar, uid, instance=None, *, observed_start=None):
    if not hass.data.get("nabu_recall_agenda") or not uid:
        return {}
    from .agenda.overlay import calendar_reference

    reference = calendar_reference(hass, calendar, uid, instance)
    if reference is None:
        return {}
    return {"agenda_event_id": reference, **({"observed_start": observed_start} if observed_start else {})}

async def check_control(hass, context, target):
    user_id = getattr(context, "user_id", None)
    if user_id:
        from homeassistant.auth.permissions.const import POLICY_CONTROL
        user = await hass.auth.async_get_user(user_id)
        if user is None or not user.permissions.check_entity(target, POLICY_CONTROL):
            raise ValueError("Nincs jogosultság a naptár módosítására")


async def confirm_series_delete(hass, entry, context, pending):
    """No model-selected arguments: recheck availability, permission and exact parent."""
    target = pending["entity_id"]
    default = entry.options.get("calendar_entity", entry.data.get("calendar_entity"))
    if not target or (target != default and (not pending["assistant"]
            or not async_should_expose(hass, pending["assistant"], target))):
        raise ValueError("A naptár már nem elérhető a hangasszisztensnek.")
    async with calendar_write_lock(hass, target):
        await check_control(hass, context, target)
        google = google_target(hass, target, entry.options.get("google_calendar_edit", False))
        if google is None:
            raise ValueError("A Google Naptár már nem elérhető írásra.")
        return await delete_confirmed_series(hass, google, pending)


async def resolve_series_reply(hass, entry, context, decision):
    from .calendar_mutation import take_series_delete_confirmation

    confirmation = take_series_delete_confirmation(hass, decision)
    if confirmation is None:
        raise ValueError("No pending confirmation")
    pending, accepted = confirmation
    if accepted is None:
        spoken = pending["prompt"]
        calendar_turn.get()["series_confirmation_prompt"] = spoken
        return {"status": "confirmation_pending", "scope": pending["scope"], "message": spoken}
    if not accepted:
        return {"status": "cancelled", "scope": pending["scope"],
                "message": f"Rendben, nem törlöm {pending['target']}."}
    outcome = await confirm_series_delete(hass, entry, context, pending)
    spoken = f"Töröltem {pending['target']}."
    if not outcome["ha_sync_confirmed"]:
        spoken += " A Google igazolta a törlést, a Home Assistant frissítése még nem igazolt."
    return {"status": "confirmed", "scope": pending["scope"], "message": spoken}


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
        utterance = calendar_user_text.get()
        if values.get("action") == "update" and utterance and re.search(
                r"\bnaptar(?:a?ba)\b", normalize_title(utterance)):
            candidates = self.calendars()
            source = select_calendar(candidates, values["calendar"]) if values.get("calendar") else None
            if any(eid != source and named_calendar(info, eid, utterance) for eid, info in candidates.items()):
                raise ValueError("Másik naptárba helyezéshez add meg az áthelyezést és a cél naptárat.")
        return await self._with_draft(edit_plan, self._edit, values)

    async def _edit(self, values):
        hass = self.hass
        ensure_calendar_write_allowed(values["action"])
        calendars = self.calendars()
        now = dt_util.now()
        values = dict(values)
        if ("event_uid" in values or "observed_start" in values) and "calendar" not in values:
            raise ValueError("Az ellenőrzött eseményhez add meg a találat naptárát")
        values["date"] = iso_day(values["date"]).isoformat()
        if values["action"] == "move":
            return await self._move(calendars, values, now)
        if "destination_calendar" in values:
            raise ValueError("Másik naptárba helyezéshez az áthelyezési művelet szükséges.")
        if "calendar" in values:
            target = select_calendar(calendars, values["calendar"])
            async with calendar_write_lock(hass, target):
                return await self._edit_target(target, calendars, values, now)
        try:
            return await self._auto_edit(calendars, values, now)
        except Exception:
            # Never let an AI turn an ambiguous cross-calendar search into a
            # narrower destructive retry. The user must clarify in a new turn.
            block_calendar_write()
            raise

    async def _move(self, calendars, values, now):
        if (set(values) - {"action", "scope", "calendar", "destination_calendar", "title", "date",
                           "event_uid", "observed_start", "original_start"}
                or values.get("scope", "single") != "single"):
            raise ValueError("Egyszerre csak egy esemény helyezhető át, az adatai módosítása nélkül.")
        source, target = (select_calendar(calendars, values[key]) for key in ("calendar", "destination_calendar"))
        utterance = calendar_user_text.get()
        if source == target or (utterance and not named_calendar(calendars[target], target, utterance)):
            raise ValueError("Nevezd meg egyértelműen a másik naptárat.")
        hass = self.hass
        evidence = query_target(hass, values) if not values.get("event_uid") else None
        if not values.get("event_uid") and not (evidence and evidence.get("observed_end")):
            raise ValueError("Az áthelyezéshez friss, egyértelmű naptártalálat szükséges.")
        async with AsyncExitStack() as locks:
            for eid in sorted((source, target)):
                await locks.enter_async_context(calendar_write_lock(hass, eid))
                await check_control(hass, self.context.context, eid)
            origin, destination = (self.google_resolver(hass, eid, self.google_enabled) for eid in (source, target))
            if not origin or not destination or origin[1] is not destination[1] or origin[2] == destination[2]:
                raise ValueError("Áthelyezéshez két írható Google-naptár kell ugyanabban a meglévő fiókban.")
            start = datetime.combine(iso_day(values["date"]), time.min, now.tzinfo)
            events = await origin[0].async_get_events(hass, start, start + timedelta(days=1))
            event = select_event_candidate(find_event_candidates(events, values, now), values, now)
            if evidence and event.end != parse_bound(evidence["observed_end"], start.date(), now.tzinfo):
                raise ValueError("Az esemény vége időközben megváltozott. Kérdezd le újra.")
            if not event.uid or event.rrule or event.recurrence_id:
                raise ValueError("Ismétlődő vagy azonosító nélküli esemény nem helyezhető át.")
            runtime = hass.data.get("nabu_recall_agenda")
            return await move_google_event(hass, origin, destination, source, target, event, runtime)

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
        if turn is not None:
            turn["calendar_assistant"] = getattr(self.context, "assistant", None)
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
            last_day = values.get("last_day_inclusive")
            if not last_day:
                raise ValueError("Hiányzik az utolsó kért nap")
            end_date = (iso_day(last_day) + timedelta(days=1)).isoformat()
        elif "last_day_inclusive" in values:
            raise ValueError("Érvénytelen dátumtartomány")
        if "date" in values:
            iso_day(values["date"])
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
        presented = [{**present_event(event), "calendar": eid,
                      "observed_start": event["start"],
                      **({"event_uid": event["uid"]} if event.get("uid") else {}),
                      **agenda_reference(hass, eid, None if event.get("rrule") and not event.get("recurrence_id")
                                         else event.get("uid"), event.get("recurrence_id")),
                      "calendar_name": calendars[eid]["name"]} for event, eid in events]
        targets = []
        for (event, _), item in zip(events, presented):
            starts = event_sort_key(event, start.tzinfo)
            identity = {key: item[key] for key in ("calendar", "observed_start", "event_uid") if key in item}
            targets.append({**identity, "title": event.get("summary", ""),
                            "observed_end": event.get("end"),
                            "date": starts.astimezone(now.tzinfo).date().isoformat()})
        record_query_targets(hass, targets, complete=not failed and period != "next")
        return {
            "title_filter": title, "title_filter_is_literal": True,
            "calendar": requested[0] if len(requested) == 1 else "all",
            "calendars_queried": [eid for eid in requested if eid not in failed],
            "calendars_failed": failed,
            "range_start": start.isoformat(), "range_end": end.isoformat(), "period": period,
            "events": presented,
            "event_count": len(events),
        }

    async def create(self, values):
        utterance = calendar_user_text.get()
        if utterance and values.get("mode") != "cancel":
            calendars = self.calendars()
            named = [eid for eid, info in calendars.items() if named_calendar(info, eid, utterance)]
            if len(named) > 1:
                raise ValueError("Melyik naptárba mentsem az eseményt?")
            values = {key: value for key, value in values.items() if key != "calendar"}
            if named:
                values["calendar"] = named[0]
        if values.get("omit_location") and not values.get("location") and home_arrival(calendar_user_text.get()):
            values = {**values, "omit_location": False, "location": "Otthon"}
        return await self._with_draft(create_plan, self.create_verified, values)

    async def _with_draft(self, planner, execute, values):
        key = draft_key()
        # Bound lock count even if the same assistant starts many conversations.
        lock_key = ("draft", hash(key) % 64)
        async with calendar_write_lock(self.hass, lock_key):
            ensure_calendar_write_allowed()
            turn = calendar_turn.get()
            correction = turn.pop("calendar_mode_correction", None) if turn is not None else None
            identity_retry = turn.pop("calendar_move_identity_retry", None) if turn is not None else None
            if correction and (planner is not correction[0]
                               or values != {"mode": "commit", "draft_id": correction[1]}):
                block_calendar_write()
                raise ValueError("Csak az azonos tervezet műveleti módja javítható")
            if identity_retry and (planner is not edit_plan
                                   or values != {"mode": "commit", "draft_id": identity_retry}):
                block_calendar_write()
                raise ValueError("A friss lekérdezés után csak ugyanennek a tervezetnek az azonosítóját add meg.")
            move_identity = planner is edit_plan and values.get("action") == "move"
            values, staged = planner(self.hass, values)
            if staged is not None:
                if turn is not None:
                    turn["calendar_draft_pending"] = staged["status"] == "pending"
                    if (not correction and staged["status"] == "pending"
                            and not staged["missing"] and not staged["held"]):
                        turn["calendar_mode_correction"] = planner, staged["draft_id"]
                        staged["status"] = "ready_for_commit"
                        staged["next_step"] = ("No write occurred. Only if the user already authorized it, "
                                               "call the same tool once with mode=commit and this draft_id alone.")
                    elif move_identity and not identity_retry and not staged["held"] and staged["missing"] == ["event_identity"]:
                        turn["calendar_move_identity_retry"] = staged["draft_id"]
                        staged["next_step"] = ("No write occurred. Query the source calendar, then retry once with "
                                               "mode=commit and this draft_id alone. Never invent an event UID.")
                    else:
                        block_calendar_write()
                    turn["calendar_write_result"] = staged
                return staged
            if turn is not None:
                turn["calendar_write_result"] = {"status": "unverified"}
            try:
                result = await execute(values)
            except SeriesConfirmationRequired as confirmation:
                result = {"status": "confirmation_required", "scope": confirmation.scope,
                          "message": str(confirmation)}
            except Exception:
                if correction or identity_retry:
                    block_calendar_write()
                raise
            finally:
                if turn is not None and (turn.get("write_attempted") or turn.get("series_confirmation_prompt")):
                    clear_draft(self.hass)
            if turn is not None:
                turn["calendar_write_result"] = result
                turn["calendar_draft_pending"] = False
            return result

    async def create_verified(self, values, *, reject_duplicate=False):
        hass, llm_context = self.hass, self.context
        ensure_calendar_write_allowed("create")
        title = values["title"].strip()
        if not title:
            raise ValueError("Hiányzó eseménynév")
        now = dt_util.now()
        date = iso_day(values["date"])
        all_day = values.get("schedule") == "all_day"
        calendars = self.calendars()
        target = select_calendar(calendars, values["calendar"]) if "calendar" in values else self.default_id
        info = calendars.get(target)
        if not target:
            raise ValueError("Nincs alapértelmezett naptár; nevezd meg a cél naptárat")
        if not info or not info["available"] or not info["writable"]:
            raise ValueError("A kért naptár nem elérhető vagy nem írható")
        payload = {"entity_id": target, "summary": title}
        location = values.get("location", "").strip()
        if location:
            if len(location) > 1024:
                raise ValueError("A naptári helyszín túl hosszú")
            payload["location"] = location
        if all_day:
            if any(k in values for k in ("start_hour", "start_minute", "end_hour", "end_minute", "duration_minutes")):
                raise ValueError("Egész napos eseményhez ne adj meg időpontot vagy időtartamot")
            if "end_date" in values:
                raise ValueError("Egész napos eseményhez az utolsó befoglalt napot add meg")
            last = values.get("last_day_inclusive")
            exclusive = (iso_day(last) + timedelta(days=1)).isoformat() if last is not None else None
            start, end = all_day_bounds(date.isoformat(), exclusive, now, lambda value, _: iso_day(value))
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
                date.isoformat(), values["start_hour"],
                values.get("start_minute", 0), now,
                duration=values.get("duration_minutes"),
                end_hour=values.get("end_hour"),
                end_minute=values.get("end_minute"),
                end_date=values.get("end_date"),
            )
            payload.update(start_date_time=start.isoformat(), end_date_time=end.isoformat())
            actual = {"all_day": False, "start": start.isoformat(), "end": end.isoformat()}
        rule = values.get("rrule")
        async with calendar_write_lock(hass, target):
            await check_control(hass, llm_context.context, target)
            google = self.google_resolver(hass, target, self.google_enabled)
            component = hass.data.get(DATA_COMPONENT)
            entity = component.get_entity(target) if component else None
            read = getattr(entity, "async_get_events", None)
            day_start = datetime.combine(date, time.min, now.tzinfo)
            day_end = day_start + timedelta(days=1)

            async def read_matches():
                if read is None:
                    return None
                try:
                    events = await read(hass, day_start, day_end)
                except Exception:
                    return None
                return {event.uid for event in events if event.uid and event.summary == title
                        and event.start == start and event.end == end
                        and (getattr(event, "location", "") or "") == location
                        and bool(getattr(event, "recurrence_id", None)) == bool(rule)}

            previous = await read_matches() if reject_duplicate or google is None or rule is not None else None
            if reject_duplicate and previous is None:
                raise ValueError("A naptár írás előtt nem ellenőrizhető")
            if reject_duplicate and previous:
                raise CalendarDuplicateEvent()
            if rule is None and google is not None:
                result = await create_google_event(hass, google, title, start, end, location=location)
                return {**result, "calendar": target, "title": title, **actual,
                        **agenda_reference(hass, target, result.get("event_uid"), observed_start=start.isoformat()),
                        "verified_write": result.get("status") == "created"}
            if rule is not None:
                # Use the same HA native entity interface and validator as the calendar UI.
                from homeassistant.components.calendar import WEBSOCKET_EVENT_SCHEMA
                if google is None:
                    raise ValueError("Az ismétlődő létrehozáshoz Google Naptár bővítés szükséges")
                rule = validate_recurrence(rule, start)
                event = WEBSOCKET_EVENT_SCHEMA({"dtstart": start, "dtend": end, "summary": title, "rrule": rule,
                                                **({"location": location} if location else {})})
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
            current = await read_matches() if previous is not None else None
        verified = current is not None and len(current - previous) == 1 and previous <= current
        return {
            "status": "service_call_succeeded",
            "calendar": target, "title": title, **actual,
            "verified_write": verified,
            **(agenda_reference(hass, target, next(iter(current - previous)), observed_start=start.isoformat())
               if verified and rule is None else {}),
        }

