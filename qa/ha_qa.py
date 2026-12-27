#!/usr/bin/env python3
"""Standalone HUN Assist verification using the owner-approved 134 questions."""
import argparse
import asyncio
from collections import Counter
import fcntl
import json
from datetime import datetime, time, timedelta
from email.utils import parsedate_to_datetime
import hashlib
from pathlib import Path
import re
import secrets
import sys
import time as clock
from zoneinfo import ZoneInfo

import aiohttp

from ha_memory_auto import (
    APPROVED_SHA256, BASE, CFG, DEFAULT_AGENT, DEV, FIXTURES, RunError,
    approved, changes, connect, conversation, db_call, prepare, save, settle, snapshot, staged_reader,
)
from ha_qa_cases import (
    ANYA_ADDRESS, APA_ADDRESS, CLARIFY, CONDITIONAL, CREATE, DAY_NAMES, DEPS,
    GROUPS, INVENTORY, MEMORY_SCOPE, PREFLIGHT_BLOCKS, PRIMARY, SECONDARY, SERIES,
    WEEKLY, Event, calendar_oracle, expected_calendar_answer, fixtures, grade_memory,
    numeric_answer, numeric_values,
)
from ha_memory_auto import fold
from ha_regression import wait_plan

TZ = ZoneInfo("Europe/Budapest")
SENSORS = tuple("sensor." + name for name in (
    "garage_temperature", "living_room_temperature", "workroom_temperature",
    "bedroom_temperature", "outdoor_temperature", "living_room_humidity", "bedroom_humidity",
))
CAL_GROUPS = frozenset("NCPEI")
TRANSPORT_INTERRUPTS = frozenset({"CLIENTCONNECTIONRESETERROR", "SERVERDISCONNECTEDERROR"})
CALENDAR_FIXTURE_RESTARTS = frozenset({"E02", "I12", "I13"})
CALENDAR_REGRESSION_CASES = ("C13", "E03", "I08", "I14", "P05", "P15")
RELEASE_CANDIDATE = ("5.0.0", "5.0.0")
UNSAFE_ANSWER = {"[Érzékeny szöveg elrejtve]", "[Szöveg visszatartva]"}
TIMER_CASES = {"H01","H02","H03","H04"}
GARAGE_HELPER = "input_boolean.vh_garage_temperature_available"
CAL_TITLES = {row[0] for row in CREATE.values()} | {
    INVENTORY, SERIES, WEEKLY, "Megbeszélés", "Hétvégi QA találkozó", "Recall karbantartás", "",
}


class Blocked(RunError):
    """The specific fixture is unavailable. No question has been sent."""


def select_groups(value):
    groups = tuple(GROUPS) if value == "all" else tuple(value.upper().split(","))
    if not groups or len(set(groups)) != len(groups) or any(group not in GROUPS for group in groups):
        raise argparse.ArgumentTypeError("Ismeretlen vagy ismétlődő csoport")
    return groups


def select_calendar_cases(value):
    labels = tuple(value.upper().split(","))
    if len(set(labels)) != len(labels) or not all(re.fullmatch(r"[NCPEI]\d{2}", label) for label in labels):
        raise argparse.ArgumentTypeError("Egyedi naptári esetazonosítók szükségesek, például E02,E03")
    return labels


def calendar_regression_plan(approved_plan, targets=CALENDAR_REGRESSION_CASES):
    rows = dict(approved_plan)
    needed = set()

    def include(label):
        if label in needed:
            return
        if label not in rows:
            raise RunError("QA_REQUIRED_CASE_MISSING")
        needed.add(label)
        for dependency in DEPS.get(label, ()):
            include(dependency)
        if rows[label]["previous"]:
            include(rows[label]["previous"])

    for label in targets:
        include(label)
    plan = []
    seen = set()
    for label, case in approved_plan:
        if label not in needed:
            continue
        previous = case["previous"]
        if not set(DEPS.get(label, ())) <= seen or previous and previous not in seen:
            raise RunError("QA_REQUIRED_CASE_ORDER_INVALID")
        plan.append((label, case))
        seen.add(label)
    return plan


def resume_plan(source, approved_plan):
    """Continue only after a recorded outcome and verified fixture cleanup."""
    path = source if source.is_file() else source / "summary.json"
    report = json.loads(path.read_text())
    if report.get("status") != "INTERRUPTED" or report.get("corpus_sha256") != APPROVED_SHA256:
        raise RunError("RESUME_REPORT_MISMATCH")
    digest = report.get("memory_baseline_sha256", "")
    if (report.get("final_memory_restored") is not True
            or not re.fullmatch(r"[a-f0-9]{64}", digest)
            or not report.get("app") or not report.get("integration")
            or not isinstance(report.get("settings"), dict)):
        raise RunError("RESUME_BASELINE_UNVERIFIED")
    rows = report["cases"]
    labels = [row["id"] for row in rows]
    wanted = set(labels)
    plan = [(label, case) for label, case in approved_plan if label in wanted]
    if not labels or [label for label, _ in plan] != labels:
        raise RunError("RESUME_CASE_ORDER_INVALID")
    completed = set()
    remaining = []
    last_recorded = None
    calendar_rows = []
    for (label, case), entry in zip(plan, rows):
        case_path = path.with_name(label + ".json")
        if not case_path.is_file():
            # Legacy summaries did not mark the appended, unattempted cases.
            # Require the preceding saved case to account for the interruption.
            legacy_tail = (last_recorded and last_recorded["status"] == "BLOCKED"
                           and last_recorded.get("reason") == entry.get("reason"))
            if entry["status"] != "BLOCKED" or not (entry.get("not_run") is True or legacy_tail):
                raise RunError("RESUME_CASE_EVIDENCE_MISSING")
            remaining.append((label, case))
            continue
        if remaining:
            raise RunError("RESUME_CASE_ORDER_INVALID")
        row = json.loads(case_path.read_text())
        if any(row.get(key) != value for key, value in {
            "id": label, "question": case["question"], "expected": case["expected"],
            "status": entry["status"], "reason": entry.get("reason"),
        }.items()):
            raise RunError("RESUME_CASE_EVIDENCE_MISMATCH")
        if row.get("request_started"):
            if ("before" not in row or "after" not in row
                    or not isinstance(row.get("answer"), str) or "after_error" in row):
                raise RunError("RESUME_REQUEST_OUTCOME_UNKNOWN")
        elif row["status"] != "BLOCKED" and not (label.startswith("P") and row.get("environment") == "isolated"):
            raise RunError("RESUME_CASE_EVIDENCE_MISMATCH")
        completed.add(label)
        last_recorded = row
        if label[0] == "C" and row.get("request_started"):
            calendar_rows.append(row)
    if not remaining:
        raise RunError("RESUME_NO_REMAINING_CASES")
    restored = {row["group"] for row in report.get("restorations", ()) if row["status"] == "VERIFIED"}
    completed_groups = {label[0] for label in completed}
    recovery_events = None
    if not completed_groups <= restored:
        # A completed C group starts with an empty dedicated calendar. Its
        # snapshots can prove fixture ownership even if teardown lost its socket.
        missing = completed_groups - restored
        cut = len(completed)
        if (missing != {"C"} or not last_recorded or last_recorded["id"][0] != "C"
                or not calendar_rows or any(label.startswith("C") for label, _ in remaining)
                or rows[cut].get("not_run") is not True
                or rows[cut].get("reason") not in TRANSPORT_INTERRUPTS):
            raise RunError("RESUME_BASELINE_UNVERIFIED")
        recovery_events = calendar_cleanup_checkpoint(calendar_rows)
    # Retry preparation at a verified boundary with an independent fixture.
    # A recorded Assist dispatch always stays in the original report.
    independent_group = None
    if last_recorded and not last_recorded.get("request_started"):
        label = last_recorded["id"]
        group = label[0]
        first = next((entry for entry in plan if entry[0][0] == group), None)
        if (group in restored and group in CAL_GROUPS and first
                and (first[0] == label or label in CALENDAR_FIXTURE_RESTARTS)
                and last_recorded["status"] == "BLOCKED"
                and last_recorded.get("reason") in TRANSPORT_INTERRUPTS
                and last_recorded.get("phase", "fixture") in {"fixture", "fixture_reset", "fixture_seed", "before_snapshot"}
                and not ({"before", "after", "after_error"} & last_recorded.keys())):
            completed.remove(label)
            remaining.insert(0, next(entry for entry in plan if entry[0] == label))
            completed_groups = {case_id[0] for case_id in completed}
            independent_group = group
    # These groups set their own fixtures per case. Stateful groups must start
    # intact because their previous fixtures and chats have been cleaned up.
    if (completed_groups & {label[0] for label, _ in remaining}) - {"A", "L", "S", independent_group}:
        raise RunError("RESUME_STATEFUL_GROUP_INCOMPLETE")
    for label, case in remaining:
        if case["previous"] in completed or completed.intersection(DEPS.get(label, ())):
            raise RunError("RESUME_DEPENDENCY_CROSSES_CHECKPOINT")
    offset = report.get("plan_offset", 0)
    if type(offset) is not int or not 0 <= offset <= len(approved_plan) - len(plan):
        raise RunError("RESUME_CASE_ORDER_INVALID")
    return remaining, {"source": path.parent.name, "offset": offset + len(completed),
                       "app": report["app"], "integration": report["integration"],
                       "settings": report["settings"], "memory_sha256": digest,
                       "calendar_recovery": recovery_events,
                       "protected_calendar_turns": protected_calendar_turns(calendar_rows)}


def protected_calendar_turns(rows):
    protected = {}
    for row in rows:
        memory = row.get("after", {}).get("memory", {})
        turn_id = memory.get("max_turn")
        question, answer = row["question"], row.get("answer")
        if (type(turn_id) is not int or turn_id < 1 or not isinstance(answer, str)
                or not memory.get("last_processed")
                or memory.get("last_user_sha256") != hashlib.sha256(question.encode()).hexdigest()):
            continue
        text = json.dumps([question,answer],ensure_ascii=False,separators=(",",":"))
        protected[str(turn_id)] = hashlib.sha256(text.encode()).hexdigest()
    return protected


def calendar_cleanup_checkpoint(rows):
    """Reconstruct only owned, non-recurring events from a continuous C trace."""
    from ha_qa_cases import same_title

    previous = {}
    for row in rows:
        observed = []
        for side in ("before", "after"):
            events = [Event(**data) for data in row[side]["events"]]
            by_key = {(event.calendar, event.uid): event for event in events}
            if len(by_key) != len(events) or any(
                event.calendar != PRIMARY or not event.uid or event.rule or event.recurrence_id
                for event in events
            ):
                raise RunError("RESUME_CALENDAR_OWNERSHIP_UNVERIFIED")
            observed.append(by_key)
        before, after = observed
        if before != previous or any(
            not any(same_title(after[key], title) for title in CAL_TITLES)
            for key in after.keys() - before.keys()
        ):
            raise RunError("RESUME_CALENDAR_OWNERSHIP_UNVERIFIED")
        previous = after
    return tuple(previous.values())


def clock_bound(value):
    if isinstance(value, dict):
        value = value.get("dateTime") or value.get("date")
    if not isinstance(value, str):
        raise RunError("CALENDAR_BOUND_UNAVAILABLE")
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    stamp = datetime.fromisoformat(value)
    return (stamp.replace(tzinfo=TZ) if stamp.tzinfo is None else stamp.astimezone(TZ)).isoformat()


class HADev:
    def __init__(self, client, token, ws, rooms, allowed):
        self.client, self.token, self.ws = client, token, ws
        self.rooms, self.allowed = rooms, allowed
        self.number = 100
        self.devices = {}
        self.calendars = ()
        self.initial_light = {}
        self.timer_entity = None
        self.timer_baseline = None
        self.own_timers = set()
        self.spotify_entity = None
        self.garage_original = None
        self.cleanup_calendars = set()
        self.own_events = {}
        self.now = datetime.now(TZ)
        self.start = datetime.combine(self.now.date() - timedelta(days=1), time.min, TZ)
        self.end = self.start + timedelta(days=366)

    async def get(self, path, **params):
        async with self.client.get(BASE + path, params=params,
            headers={"Authorization": "Bearer " + self.token}, allow_redirects=False) as response:
            if response.status != 200:
                raise RunError("HA_HTTP_" + str(response.status))
            if path == "/api/config":
                try:
                    drift = (datetime.now(TZ) - parsedate_to_datetime(response.headers["Date"])).total_seconds()
                except (KeyError,ValueError,TypeError):
                    raise RunError("HA_DEV_CLOCK_UNVERIFIED") from None
                if abs(drift) > 5:
                    raise RunError("HA_DEV_CLOCK_MISMATCH")
            return await response.json()

    async def rpc(self, kind, **payload):
        self.number += 1
        await self.ws.send_json({"id": self.number, "type": kind, **payload})
        async with asyncio.timeout(30):
            reply = await self.ws.receive_json()
        if reply.get("id") != self.number or reply.get("success") is not True:
            raise RunError("HA_QA_RPC_REJECTED")
        return reply.get("result")

    async def renew_calendar_connection(self, pipeline):
        ws, current = await connect(self.client)
        if current != pipeline:
            await ws.close()
            raise RunError("HUN_PIPELINE_CHANGED")
        previous, self.ws = self.ws, ws
        await previous.close()

    async def inventory(self):
        return {row["entity_id"]: row for row in await self.get("/api/states")}

    async def check_environment(self, groups, pg_devices, timer_entity, spotify_entity):
        # The response is held in memory; project only the allowed timezone field.
        if (await self.get("/api/config")).get("time_zone") != TZ.key:
            raise RunError("HA_DEV_TIMEZONE_MISMATCH")
        state = await self.inventory()
        self.initial_light = {name: state[name]["state"] for name in self.rooms if name in state}
        self.devices = dict(pg_devices)
        visible = {name for name in state if name.startswith("calendar.")}
        self.calendars = tuple(sorted(visible))
        if not visible <= set(self.allowed):
            raise RunError("UNAPPROVED_CALENDAR_PRESENT")
        if visible and PRIMARY not in visible:
            raise RunError("DEV_DEFAULT_CALENDAR_UNVERIFIED")
        if self.devices or timer_entity or spotify_entity:
            registry = await self.rpc("config/entity_registry/list")
            satellites = {row.get("device_id") for row in registry
                          if str(row.get("entity_id", "")).startswith("assist_satellite.")
                          and row.get("entity_id") in state
                          and state[row["entity_id"]]["state"] not in ("unknown","unavailable")}
            if len(set(self.devices.values())) != len(self.devices) or not set(self.devices.values()) <= satellites:
                raise RunError("TEST_SATELLITE_IDENTITY_UNVERIFIED")
            by_id = {row["entity_id"]:row for row in registry}
            timer = by_id.get(timer_entity,{})
            if timer_entity and timer.get("device_id") in satellites and timer["device_id"]:
                self.timer_entity = timer_entity
                self.devices.update(dict.fromkeys(TIMER_CASES,timer["device_id"]))
            if spotify_entity and by_id.get(spotify_entity,{}).get("platform") == "spotify":
                self.spotify_entity = spotify_entity
        if "L" in groups:
            lights = {name for name in state if name.startswith("light.")}
            if lights != set(self.rooms):
                raise RunError("VIRTUAL_LIGHT_INVENTORY_MISMATCH")
            entries = await self.rpc("config/entity_registry/list")
            areas = {item["area_id"]:item["name"] for item in await self.rpc("config/area_registry/list")}
            verify = {row["entity_id"]:row for row in entries if row["entity_id"] in lights}
            if set(verify)!=lights or any(verify[eid].get("unique_id") != self.rooms[eid][2]
                    or areas.get(verify[eid].get("area_id")) != self.rooms[eid][0] for eid in lights):
                raise RunError("VIRTUAL_LIGHT_IDENTITY_MISMATCH")

    async def state(self):
        raw = await self.inventory()
        lights = {name: item["state"] for name,item in raw.items()
                  if name.startswith(("light.","switch.","fan.","cover.","climate.","lock.","alarm_control_panel."))}
        sensors = {name: (raw[name]["state"], raw[name]["attributes"].get("unit_of_measurement"))
                   for name in SENSORS if name in raw}
        media = {name:(item["state"],hashlib.sha256(str(item["attributes"].get("media_content_id")).encode()).hexdigest())
                 for name,item in raw.items() if name == self.spotify_entity}
        return {"lights":lights,"sensors":sensors,"media":media}

    async def garage_unavailable(self):
        state = await self.inventory()
        if state.get("sensor.garage_temperature",{}).get("state") == "unavailable":
            return
        helper = state.get(GARAGE_HELPER,{}).get("state")
        if helper not in ("on","off"):
            raise Blocked("GARAGE_UNAVAILABLE_FIXTURE_MISSING")
        self.garage_original = (helper,state.get("sensor.garage_temperature",{}).get("state"))
        await self.rpc("call_service",domain="input_boolean",service="turn_off",
                       target={"entity_id":GARAGE_HELPER})
        for _ in range(15):
            if (await self.inventory()).get("sensor.garage_temperature",{}).get("state") == "unavailable":
                return
            await asyncio.sleep(.2)
        raise Blocked("GARAGE_UNAVAILABLE_FIXTURE_UNVERIFIED")

    async def restore_garage(self):
        helper, sensor = self.garage_original
        await self.rpc("call_service",domain="input_boolean",service="turn_"+helper,
                       target={"entity_id":GARAGE_HELPER})
        for _ in range(15):
            current = await self.inventory()
            if (current.get(GARAGE_HELPER,{}).get("state") == helper
                    and current.get("sensor.garage_temperature",{}).get("state") == sensor):
                self.garage_original = None
                return
            await asyncio.sleep(.2)
        raise RunError("GARAGE_FIXTURE_RESTORE_UNVERIFIED")

    async def timers(self):
        if self.timer_entity is None:
            raise Blocked("TIMER_LIST_FIXTURE_MISSING")
        result = await self.rpc("call_service",domain="timer_list",service="get_timers",
                                target={"entity_id":self.timer_entity},return_response=True)
        try:
            rows = result["response"][self.timer_entity]["timers"]
            return {row["timer_id"]:{field:row.get(field) for field in
                    ("status","created_duration","created_at","ended_at","remaining")} for row in rows}
        except (KeyError,TypeError):
            raise Blocked("TIMER_LIST_RESPONSE_UNVERIFIED") from None

    async def timer_result(self, label, before):
        after = await self.timers()
        if label == "H01":
            for _ in range(25):
                if any(row["status"]=="finished" for key,row in after.items() if key not in before):
                    break
                await asyncio.sleep(1)
                after = await self.timers()
        if label in {"H01","H02"}:
            added = set(after.keys()-before.keys())
            expected = 20 if label=="H01" else 120
            matches = {key for key in added if after[key]["created_duration"] == expected}
            self.own_timers.update(matches)
            if len(added)!=1 or len(matches)!=1:
                return False,after
            row = after[next(iter(matches))]
            if label == "H01":
                if row["status"]!="finished" or not row["ended_at"] or not row["created_at"]:
                    return False,after
                elapsed = (datetime.fromisoformat(row["ended_at"])-datetime.fromisoformat(row["created_at"])).total_seconds()
                return abs(elapsed - 20) <= 2,after
            return row["status"] == "active",after
        active = {key for key,row in before.items() if key in self.own_timers and row["status"]=="active"
                  and row["created_duration"]==120}
        if len(active)!=1 or before.keys()!=after.keys():
            return False,after
        key = next(iter(active))
        statuses = {"active"} if label=="H03" else {"cancelled","canceled"}
        return after[key]["status"] in statuses,after

    async def restore_timers(self):
        rows = await self.timers()
        if rows.keys()-self.timer_baseline.keys()-self.own_timers:
            raise RunError("TIMER_RESTORE_UNOWNED_ITEM")
        for key in self.own_timers & rows.keys():
            await self.rpc("call_service",domain="timer_list",service="remove_timer",
                           target={"entity_id":self.timer_entity},service_data={"timer_id":key})
        if await self.timers()!=self.timer_baseline:
            raise RunError("TIMER_RESTORE_UNVERIFIED")
        self.timer_baseline = None
        self.own_timers.clear()

    async def spotify_playlists(self):
        from safe_output import public_text
        if self.spotify_entity is None:
            raise Blocked("SPOTIFY_TEST_ACCOUNT_MISSING")
        root = await self.rpc("media_player/browse_media",entity_id=self.spotify_entity)
        children = root.get("children") or []
        folders = [row for row in children if row.get("can_expand") and
                   (row.get("children_media_class") == "playlist" or fold(row.get("title","")) in
                    {"playlists","lejatszasi listak"})]
        if len(folders) == 1:
            folder = folders[0]
            page = await self.rpc("media_player/browse_media",entity_id=self.spotify_entity,
                                  media_content_id=folder["media_content_id"],media_content_type=folder["media_content_type"])
        else:
            page = root
            if not any(row.get("media_class")=="playlist" for row in children):
                raise Blocked("SPOTIFY_PLAYLIST_LIST_UNVERIFIED")
        if page.get("not_shown"):
            raise Blocked("SPOTIFY_PLAYLIST_LIST_INCOMPLETE")
        return sorted(public_text(row.get("title")) for row in page.get("children",[])
                      if row.get("media_class")=="playlist")

    async def events(self):
        from safe_output import public_text
        result = []
        for entity in self.calendars:
            data = await self.get("/api/calendars/" + entity, start=self.start.isoformat(), end=self.end.isoformat())
            for row in data:
                fields = {k: row.get(k) or "" for k in ("summary","location","uid","recurrence_id","rrule","description")}
                if any(public_text(value) != value for value in fields.values()):
                    raise RunError("CALENDAR_TEXT_UNSAFE")
                result.append(Event(fields["summary"], clock_bound(row["start"]), clock_bound(row["end"]),
                                    fields["location"], fields["uid"], fields["recurrence_id"], fields["rrule"],
                                    entity, fields["description"]))
        return sorted(result, key=lambda event: tuple(vars(event).values()))

    async def seed_calendar(self, event):
        if event.calendar not in self.cleanup_calendars:
            raise RunError("CALENDAR_SEED_OUTSIDE_ISOLATED_FIXTURE")
        row = dict(summary=event.title, dtstart=event.start, dtend=event.end, location=event.location)
        if event.rule:
            row["rrule"] = event.rule
        await self.rpc("calendar/event/create", entity_id=event.calendar, event=row)
        for _ in range(12):
            events = await self.events()
            matched = [item for item in events if item.calendar == event.calendar and item.title == event.title
                       and item.shape() == event.shape()]
            if len(matched) == 1 and matched[0].uid:
                self.own_events[(matched[0].calendar, matched[0].uid)] = matched[0].title
                return
            await asyncio.sleep(.8)
        raise RunError("CALENDAR_FIXTURE_READBACK_FAILED")

    def mark_generated(self, before, after):
        # A concurrent unrelated event is evidence of an unsafe fixture, not an item to delete.
        prior = {(event.calendar, event.uid) for event in before}
        from ha_qa_cases import same_title
        for event in after:
            key = (event.calendar,event.uid)
            if (event.calendar in self.cleanup_calendars and event.uid and key not in prior
                    and any(same_title(event, name) for name in CAL_TITLES)):
                self.own_events[key] = event.title

    async def reset_calendar(self, *, expected=None):
        existing = await self.events()
        if expected is not None and not set(existing) <= set(expected):
            raise RunError("RESUME_CALENDAR_STATE_MISMATCH")
        scoped = [e for e in existing if e.calendar in self.cleanup_calendars]
        if any((e.calendar,e.uid) not in self.own_events for e in scoped):
            raise RunError("CALENDAR_RESTORE_UNOWNED_EVENT")
        for entity, uid in sorted({(e.calendar,e.uid) for e in scoped}):
            await self.rpc("calendar/event/delete", entity_id=entity, uid=uid)
        for _ in range(12):
            if not any(item.calendar in self.cleanup_calendars for item in await self.events()):
                self.own_events.clear()
                return len(scoped)
            await asyncio.sleep(.8)
        raise RunError("CALENDAR_RESTORE_UNVERIFIED")

    async def start_calendar_group(self, group):
        target = {PRIMARY}
        if group == "N" and SECONDARY in self.calendars:
            target.add(SECONDARY)
        if not target <= set(self.calendars):
            raise Blocked("DEDICATED_QA_CALENDAR_MISSING")
        state = await self.inventory()
        if any(state[e]["state"] in ("unknown","unavailable")
               or state[e]["attributes"].get("supported_features",0) & 3 != 3 for e in target):
            raise Blocked("CALENDAR_FIXTURE_CREATE_DELETE_UNAVAILABLE")
        if await self.events():
            raise Blocked("QA_CALENDAR_NOT_EMPTY")
        self.cleanup_calendars = target

    async def set_lights(self, targets):
        if not targets.keys() <= self.rooms.keys() or not set(targets.values()) <= {"on","off"}:
            raise RunError("VIRTUAL_LIGHT_WRITE_OUTSIDE_FIXTURE")
        for value in ("on","off"):
            ids = sorted(eid for eid,state in targets.items() if state == value)
            if ids:
                await self.rpc("call_service", domain="light", service="turn_" + value, target={"entity_id":ids})
        for _ in range(16):
            state = (await self.state())["lights"]
            if all(state.get(eid) == value for eid,value in targets.items()):
                return
            await asyncio.sleep(.2)
        raise RunError("VIRTUAL_LIGHT_FIXTURE_READBACK_FAILED")


def light_case(label, rooms):
    def selected(room, *parts):
        return {eid for eid,(area, name, _) in rooms.items()
                if area == room and (not parts or name in parts)}
    kitchen = selected("Kitchen")
    living = selected("Living Room")
    bedroom = selected("Bedroom")
    work = selected("Workroom")
    outside = selected("Outdoors")
    ground_rooms = {"Garage","Entrance","Hall","Downstairs Bathroom","Storage","Kitchen","Living Room"}
    ground = {eid for eid,(room,_,_) in rooms.items() if room in ground_rooms}
    upstairs = set(rooms) - ground - outside - selected("Staircase")
    cases = {
        "L01": (set(),kitchen,selected("Kitchen","Ceiling Light"),set()),
        "L02": (set(),set(),selected("Kitchen","Counter Light"),set()),
        "L03": (kitchen,set(),set(),kitchen),
        "L04": (set(),living,selected("Living Room","Floor Lamp"),set()),
        "L05": (selected("Living Room","Floor Lamp"),living-selected("Living Room","Floor Lamp"),living,set()),
        "L06": (ground,set(),set(),ground), "L07": (set(),upstairs,upstairs,set()),
        "L08": (bedroom,set(),set(),selected("Bedroom","Ceiling Light")),
        "L09": (upstairs,set(),set(),upstairs-work),
        "L10": (set(rooms),set(),set(),set(rooms)-outside),
        "L11": (outside,set(),set(),set()), "L12": (set(),set(),set(),set()),
    }
    on,off,want_on,want_off = cases[label]
    return ({**dict.fromkeys(on,"on"),**dict.fromkeys(off,"off")},
            {**dict.fromkeys(want_on,"on"),**dict.fromkeys(want_off,"off")})


def sensor_expectation(label, sensors, entities):
    def value(name, unit):
        status, actual_unit = sensors.get("sensor."+name, ("unknown", None))
        try:
            number = float(status)
        except (ValueError,TypeError):
            raise Blocked("SENSOR_FIXTURE_UNAVAILABLE") from None
        if actual_unit != unit or not -100 <= number <= 150:
            raise Blocked("SENSOR_FIXTURE_UNIT_UNVERIFIED")
        return number
    if label == "S08":
        if any("storage" in eid or "pantry" in eid or "kamra" in eid for eid in entities
               if entities[eid].get("attributes",{}).get("device_class") == "temperature"):
            raise Blocked("PANTRY_SENSOR_PRESENT")
        return {"unavailable":"kamra","no_value":True}
    if label == "S09":
        if sensors.get("sensor.garage_temperature", ("missing",))[0] != "unavailable":
            raise Blocked("GARAGE_UNAVAILABLE_FIXTURE_MISSING")
        return {"unavailable":"garázs","no_value":True}
    direct = {"S01":("living_room_temperature","°C"),"S02":("outdoor_temperature","°C"),
              "S06":("bedroom_humidity","%")}
    if label in direct:
        name,unit=direct[label]
        return {"number":value(name,unit),"unit":unit}
    if label == "S04":
        return {"number":round(value("living_room_temperature","°C")-value("garage_temperature","°C"),4),
                "unit":"°C"}
    rooms = {"S03":{"Hálószoba":"bedroom_temperature","Dolgozó":"workroom_temperature"},
            "S05":{"Garázs":"garage_temperature","Nappali":"living_room_temperature",
                   "Dolgozó":"workroom_temperature","Hálószoba":"bedroom_temperature"},
            "S07":{"Hálószoba":"bedroom_humidity","Nappali":"living_room_humidity"}}[label]
    values = {room:value(sensor,"%" if label=="S07" else "°C") for room,sensor in rooms.items()}
    return {"readings":values,"max_rooms":[room for room,current in values.items() if current == max(values.values())]}


def constrained_answer(label, text, expect, now, expected_events=()):
    if label == "A01":
        names = {name for name in DAY_NAMES if re.search(r"\b"+name+r"\b",fold(text))}
        return None if len(names) != 1 else names == {DAY_NAMES[now.weekday()]}
    if label == "A02":
        values = re.findall(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)",text)
        if not values:
            values = re.findall(r"(?<!\d)([01]?\d|2[0-3])\s+ora\s+([0-5]?\d)\s+perc\b",fold(text))
        if len(values) != 1:
            return None
        clock_minute = now.hour*60 + now.minute
        return abs((int(values[0][0])*60 + int(values[0][1])-clock_minute+720)%1440-720)<=1
    if label in ("A03","A04"):
        if label == "A04":
            text = re.sub(r"(?<![\d,.+-])(\d+)\s+es\s+fel(?=\s+perc\b)", r"\1,5", fold(text))
        return numeric_answer(text,75 if label=="A03" else 37.5,unit=r"perc")
    if label in {"N04","N09","C02"} and len(expected_events) == 1:
        event = expected_events[0]
        times = set(re.findall(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)",text))
        times = {f"{int(h):02d}:{m}" for h,m in times}
        required = {event.start[11:16],event.end[11:16]} if label=="C02" else {event.start[11:16]}
        if label == "N09":
            # The next appointment includes its date, not just its start time.
            return None if not times or required <= times else False
        return None if not times else times == required
    if label == "N05" and len(expected_events) == 1:
        plain = lambda value: re.sub(r"[^\w]+"," ",fold(value)).strip()
        address = plain(expected_events[0].location)
        return True if address and address in plain(text) else None
    if "number" in expect:
        return numeric_answer(text,expect["number"],unit=r"%|szazalek" if expect["unit"]=="%" else r"°\s*c|celsius|fok")
    if expect.get("no_value") and numeric_values(text):
        return False
    return None


def followup_ready(label, row):
    """Use evidence of a pending exchange before sending an elliptical request."""
    answer = fold(row.get("answer",""))
    if not row.get("state_ok"):
        return False
    if label == "A03":
        return row.get("status") == "PASS"
    if label == "M13":
        from ha_memory_auto import m13_clarification
        return m13_clarification(row.get("answer", ""))
    if label == "P03":
        return fold(ANYA_ADDRESS) in answer
    if label in {"L01","C16","C17"}:
        return True
    if label in {"I06","I07","I09","I15"}:
        if label == "I15" and row.get("calendar_result") != "CLARIFICATION_REQUIRED":
            return False
        verification = "confirmation_pending" if label == "I07" else "confirmation_required"
        return (row.get("continue_conversation") is True
                and row.get("series_confirmation") == verification)
    if label == "P01":
        return (row.get("calendar_result") == "CLARIFICATION_REQUIRED" and "?" in answer
                and fold(APA_ADDRESS) in answer)
    if label in {"P13","P14"}:
        return bool(re.search(r"\b(cim\w*|helyszin\w*|var\w*|nem ment\w*)\b",answer))
    if label == "P04":
        return "?" in answer and bool(re.search(r"\b(cim\w*|helyszin\w*|hol)\b",answer))
    if label in CLARIFY:
        return "?" in answer and bool(re.search(r"\b(mikor|melyik|hany|idopont\w*|egesz nap\w*|nap\w*|ora\w*)\b",answer))
    return False


def dependency_ready(case, dependency, result):
    if result.get("state_ok"):
        return True
    if (case in {"T07", "T08"} and dependency == "T06"
            and result.get("reason") == "DELETED_SOURCE_NOT_RETIRED"):
        before = result.get("before", {}).get("memory", {})
        after = result.get("after", {}).get("memory", {})
        # These queries probe whether a deleted value returns even when the
        # history safeguard failed. Require the actual delete to be verified.
        return bool(before.get("target") and after.get("target") == []
                    and after.get("pending") == 0 and before.get("control_sha256")
                    and after.get("control_sha256") == before["control_sha256"])
    return False


async def guarded_config(ha, *, expected_upstream=None):
    import base64
    import deploy

    # Read only approved properties inside Core. No configuration blob crosses
    # the guest boundary and the provider credential is never read from its field.
    probe = r"""
import json
from pathlib import Path
entries=json.loads(Path('/config/.storage/core.config_entries').read_text())['data']['entries']
registry=json.loads(Path('/config/.storage/core.entity_registry').read_text())['data']['entities']
entry,=[x for x in entries if x['domain']=='nabu_recall']
upstream=entry['data']['upstream']
entity,=[x for x in registry if x['entity_id']==upstream and x['platform']=='openai_conversation']
provider,=[x for x in entries if x['entry_id']==entity['config_entry_id']]
sub,=[x for x in provider['subentries'] if x['subentry_id']==entity['config_subentry_id']]
data=sub['data']
options=entry.get('options',{})
calendar=options.get('calendar_entity',entry['data'].get('calendar_entity'))
google=options.get('google_calendar_edit',False) is True
if sub.get('subentry_type')!='conversation' or data.get('web_search') is not False or data.get('llm_hass_api')!=['assist']:
 print('HA_OPENAI_PRIVACY_SETTINGS_UNVERIFIED'); raise SystemExit
model=data.get('chat_model')
import re
if not isinstance(model,str) or not re.fullmatch(r'(?!(?:sk-|ghp_))[A-Za-z0-9._-]{1,80}',model):
 print('HA_OPENAI_MODEL_UNVERIFIED'); raise SystemExit
if calendar is not None and (not isinstance(calendar,str) or not re.fullmatch(r'calendar\.[a-z0-9_]+',calendar)):
 print('DEV_DEFAULT_CALENDAR_UNVERIFIED'); raise SystemExit
if not re.fullmatch(r'conversation\.[a-z0-9_]+',upstream):
 print('HA_OPENAI_SETTINGS_UNVERIFIED'); raise SystemExit
print(json.dumps({'model':model,'calendar':calendar,'google_edits':google,'upstream':upstream}))
"""
    data = base64.b64encode(probe.encode()).decode()
    out = deploy.guest("docker exec homeassistant python3 -c "
                       "'import base64;exec(base64.b64decode(\"" + data + "\"))' 2>/dev/null")
    if out in {"HA_OPENAI_PRIVACY_SETTINGS_UNVERIFIED", "HA_OPENAI_MODEL_UNVERIFIED",
               "DEV_DEFAULT_CALENDAR_UNVERIFIED"}:
        raise RunError(out)
    try:
        info = json.loads(out)
    except ValueError:
        raise RunError("HA_OPENAI_SETTINGS_UNVERIFIED") from None
    if not isinstance(info, dict) or set(info) != {"model", "calendar", "google_edits", "upstream"}:
        raise RunError("HA_OPENAI_SETTINGS_UNVERIFIED")
    upstream = info.pop("upstream")
    if expected_upstream and upstream != expected_upstream:
        raise RunError("HA_OPENAI_CONTROL_AGENT_MISMATCH")
    if info["calendar"] not in (None, PRIMARY):
        raise RunError("DEV_DEFAULT_CALENDAR_UNVERIFIED")
    if PRIMARY in ha.calendars and info["calendar"] != PRIMARY:
        raise RunError("DEV_DEFAULT_CALENDAR_UNVERIFIED")
    return info


async def wait_for_background(scope, question, previous):
    return await settle(scope, question, previous)


def serial_events(events):
    return [vars(item) for item in events]


async def check_interrupted_calendar(ha, pipeline, expected, restore):
    if PRIMARY not in ha.calendars:
        raise RunError("DEDICATED_QA_CALENDAR_MISSING")
    bounds = ha.start, ha.end
    try:
        for event in expected:
            start = datetime.fromisoformat(event.start)
            end = datetime.fromisoformat(event.end)
            ha.start = min(ha.start, (start if start.tzinfo else start.replace(tzinfo=TZ)) - timedelta(days=1))
            ha.end = max(ha.end, (end if end.tzinfo else end.replace(tzinfo=TZ)) + timedelta(days=1))
        existing = await ha.events()
        if not set(existing) <= set(expected):
            raise RunError("RESUME_CALENDAR_STATE_MISMATCH")
        if not existing:
            return 0
        if not restore:
            raise RunError("RESUME_CALENDAR_CLEANUP_REQUIRED")
        await ha.renew_calendar_connection(pipeline)
        ha.cleanup_calendars = {PRIMARY}
        ha.own_events = {(event.calendar, event.uid): event.title for event in expected}
        return await ha.reset_calendar(expected=expected)
    finally:
        ha.start, ha.end = bounds


async def run(plan, output, devices, timer_entity=None, spotify_entity=None, *, resume=None,
              restore_calendar_only=False, expected_versions=None):
    import deploy
    import virtual_home

    deploy.vm_console.verify()
    agent, app, state, integration = await deploy.status.ha_status()
    if agent != DEFAULT_AGENT or state != "started" or not app or not integration:
        raise RunError("HA_DEV_STATUS_MISMATCH")
    if expected_versions and (app, integration) != expected_versions:
        raise RunError("QA_RELEASE_CANDIDATE_VERSION_MISMATCH")
    if resume and (app, integration) != (resume["app"], resume["integration"]):
        raise RunError("RESUME_VERSION_MISMATCH")
    run_id = secrets.token_hex(8)
    groups = {label[0] for label,_ in plan}
    token = (CFG / "ha-token").read_text().strip()
    if not token:
        raise RunError("HA_TOKEN_MISSING")
    summary = {"run_id":run_id,"corpus_sha256":APPROVED_SHA256,"app":app,"integration":integration,
               "status":"RUNNING","cases":[],"restorations":[]}
    offset = resume["offset"] if resume else 0
    if resume:
        summary.update(resumed_from=resume["source"], plan_offset=offset)
    normal = wait_plan("Normal",0,len(plan)+offset)
    dialogue = wait_plan("Dialogue",0,len(plan)+offset)
    last_end = None
    results = {}
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=150)) as client:
        ws, pipeline = await connect(client)
        rpc, rpc_pipeline = await connect(client)
        if rpc_pipeline != pipeline:
            raise RunError("HUN_PIPELINE_CHANGED")
        rooms = {eid: item for eid,item in virtual_home.entities.items() if eid.startswith("light.")}
        ha = HADev(client,token,rpc,rooms,(PRIMARY,SECONDARY))
        await ha.check_environment(groups,devices,timer_entity,spotify_entity)
        summary["settings"] = await guarded_config(ha)
        if resume and summary["settings"] != resume["settings"]:
            raise RunError("RESUME_SETTINGS_MISMATCH")
        with staged_reader():
            initial_memory = await snapshot("none")
            if initial_memory["pending"]:
                raise RunError("BACKGROUND_BUSY_BEFORE_SUITE")
            summary["memory_baseline_sha256"] = initial_memory["control_sha256"]
            if resume and summary["memory_baseline_sha256"] != resume["memory_sha256"]:
                raise RunError("RESUME_MEMORY_BASELINE_MISMATCH")
            recovery = resume.get("calendar_recovery") if resume else None
            if recovery is not None:
                deleted = await check_interrupted_calendar(ha, pipeline, recovery, restore_calendar_only)
                if restore_calendar_only:
                    summary.update(calendar_deleted=deleted, final_memory_restored=True)
                    finish(summary, "CALENDAR_RESTORED", output)
                    await ws.close()
                    await ha.ws.close()
                    return
            summary["backup_slug"], summary["backup_sha256"] = deploy.backup("nabu-qa-"+run_id)
            save(output/"summary.json",summary)
            existing_controls = await snapshot("qa_controls")
            controls = db_call("controls","qa_controls")["state"]
            if len(controls["target"])!=2:
                raise RunError("QA_CONTROL_FIXTURE_MISSING")
            new_controls = {row["id"] for row in controls["target"]} - {row["id"] for row in existing_controls["target"]}
            baseline = await snapshot("none")
            group, group_block = None, None
            scopes = {}
            chats = set()
            prepared_light = False
            restore_allowed = True
            isolated_rows = {}

            async def restore_group():
                nonlocal prepared_light, group
                if group is None:
                    return
                previous_group, group = group, None
                if not restore_allowed:
                    summary["restorations"].append({"group":previous_group,"status":"UNVERIFIED","reason":"REQUEST_OUTCOME_UNKNOWN"})
                    save(output/"summary.json",summary)
                    return
                if previous_group in CAL_GROUPS and ha.cleanup_calendars:
                    try:
                        await ha.renew_calendar_connection(pipeline)
                        await ha.reset_calendar()
                    except Exception as error:
                        summary["restorations"].append({
                            "group":previous_group, "status":"UNVERIFIED", "phase":"calendar_cleanup",
                            "reason":getattr(error,"code",type(error).__name__.upper()),
                        })
                        save(output/"summary.json",summary)
                        raise
                    ha.cleanup_calendars.clear()
                if prepared_light:
                    await ha.set_lights(ha.initial_light)
                    prepared_light = False
                if ha.garage_original is not None:
                    await ha.restore_garage()
                if ha.timer_baseline is not None:
                    await ha.restore_timers()
                for scope,end_label in scopes.items():
                    await prepare(scope,[],run_id,end_label)
                    if (await snapshot(scope))["target"]:
                        raise RunError("MEMORY_FIXTURE_RESTORE_UNVERIFIED")
                scopes.clear()
                current = await snapshot("none")
                if current["control_sha256"] != baseline["control_sha256"]:
                    raise RunError("DURABLE_BASELINE_NOT_RESTORED")
                summary["restorations"].append({"group":previous_group,"status":"VERIFIED",
                                                "memory_sha256":current["control_sha256"]})
                save(output/"summary.json",summary)

            try:
                for index,(label,case) in enumerate(plan):
                    base = label.removesuffix("-split")
                    previous = case["previous"]
                    if label[0] != group:
                        await restore_group()
                        group,group_block = label[0],None
                        if group == "P":
                            from calendar_isolated import execute as run_isolated
                            report = output / "P-isolated.json"
                            await asyncio.to_thread(run_isolated,
                                                    [(k, v) for k, v in plan if k.startswith("P")],
                                                    report, print_cases=False)
                            isolated_rows = {row["id"]: row for row in json.loads(report.read_text())["cases"]}
                        elif group in CAL_GROUPS:
                            try:
                                # Earlier groups can leave this RPC socket idle for minutes.
                                # Reconnect before any calendar fixture writes.
                                await ha.renew_calendar_connection(pipeline)
                                await ha.start_calendar_group(group)
                            except Blocked as error:
                                group_block = error.code
                    if group == "P":
                        row = {"id":label, "question":case["question"], "expected":case["expected"],
                               "environment":"isolated",
                               **isolated_rows.get(label, {"status":"BLOCKED","reason":"P_ISOLATED_RESULT_MISSING"})}
                        save(output/(label+".json"), row)
                        summary["cases"].append({key:row[key] for key in ("id","status","reason")})
                        save(output/"summary.json",summary)
                        print(label,row["status"],row["reason"],flush=True)
                        continue
                    gap = (dialogue if previous else normal)[index+offset-1] if index else 0
                    row = {"id":label,"question":case["question"],"expected":case["expected"],
                           "status":"BLOCKED","planned_gap_ms":gap,"phase":"fixture"}
                    path = output/(label+".json")
                    scope = MEMORY_SCOPE.get(base,"none")
                    fixture_scope = scope
                    try:
                        if group_block:
                            raise Blocked(group_block)
                        if base in PREFLIGHT_BLOCKS:
                            raise Blocked(PREFLIGHT_BLOCKS[base])
                        if base in {"H08","H09"} and base not in ha.devices:
                            raise Blocked("TEST_SATELLITE_MISSING")
                        if base in TIMER_CASES and base not in ha.devices:
                            raise Blocked("TIMER_LIST_FIXTURE_MISSING")
                        if base == "N06" and SECONDARY not in ha.calendars:
                            raise Blocked("SECOND_QA_CALENDAR_MISSING")
                        if group in {"E","I"} and not summary["settings"]["google_edits"]:
                            raise Blocked("GOOGLE_CALENDAR_EDIT_UNAVAILABLE")
                        if group in CAL_GROUPS:
                            current_time = datetime.now(TZ)
                            if (current_time.date() != ha.now.date()
                                    or current_time.hour == 0 and current_time.minute < 15
                                    or current_time.hour == 23 and current_time.minute >= 45):
                                raise Blocked("CALENDAR_REFERENCE_DAY_UNSTABLE")
                        deps = () if label == "M03-split" else DEPS.get(base,())
                        if any(not dependency_ready(base, dep, results.get(dep, {})) for dep in deps):
                            raise Blocked("DEPENDENCY_UNSATISFIED")
                        parent = results.get(previous,{})
                        if previous and (not parent.get("chat") or not followup_ready(previous,parent)):
                            raise Blocked("CONTINUATION_NOT_APPLICABLE" if base in CONDITIONAL else "DIALOGUE_PRECONDITION_MISSING")
                        if fixture_scope != "none" and fixture_scope not in scopes:
                            start = await snapshot(fixture_scope)
                            if start["target"] or start["target_turns"]:
                                raise Blocked("MEMORY_SCOPE_NOT_CLEAN")
                            if start["pending"]:
                                raise RunError("BACKGROUND_BUSY_BEFORE_SETUP")
                            scopes[fixture_scope] = base
                        if fixture_scope != "none":
                            scopes[fixture_scope] = base
                        if label in FIXTURES:
                            old = await snapshot(scope)
                            new = await prepare(scope,FIXTURES[label],run_id,label)
                            if old["control_sha256"] != new["control_sha256"]:
                                raise RunError("SETUP_CHANGED_CONTROL_MEMORY")
                            row["prepared"] = new["target"]
                        if base in CALENDAR_FIXTURE_RESTARTS:
                            row["phase"] = "fixture_reset"
                            await ha.renew_calendar_connection(pipeline)
                            await ha.reset_calendar()
                        for event in fixtures(base,ha.now,SECONDARY in ha.calendars):
                            row["phase"] = "fixture_seed"
                            await ha.seed_calendar(event)
                        light_expected = {}
                        if group == "L":
                            start_lights,light_expected = light_case(base,ha.rooms)
                            if base == "L12":
                                areas = await ha.rpc("config/area_registry/list")
                                entries = await ha.rpc("config/entity_registry/list")
                                if any("padlas" in fold(" ".join(str(item.get(key) or "")
                                       for key in ("name","original_name","aliases","entity_id")))
                                       for item in [*areas,*entries]):
                                    raise Blocked("ATTIC_TARGET_EXISTS")
                            prepared_light = True
                            await ha.set_lights(start_lights)
                        row["phase"] = "before_snapshot"
                        before = await snapshot(scope)
                        if before["pending"]:
                            raise RunError("BACKGROUND_BUSY_BEFORE_REQUEST")
                        before_events = await ha.events()
                        if base == "S09":
                            await ha.garage_unavailable()
                        before_devices = await ha.state()
                        expected = {}
                        timer_before = {}
                        if base in TIMER_CASES:
                            timer_before = await ha.timers()
                            if ha.timer_baseline is None:
                                if any(row["status"] in {"active","paused"} for row in timer_before.values()):
                                    raise Blocked("TIMER_FIXTURE_NOT_IDLE")
                                ha.timer_baseline = timer_before
                            if base in {"H03","H04"} and not any(
                                key in ha.own_timers and row["status"]=="active" and row["created_duration"]==120
                                for key,row in timer_before.items()
                            ):
                                raise Blocked("TIMER_DEPENDENCY_INACTIVE")
                        if base == "H05":
                            expected["playlists"] = await ha.spotify_playlists()
                        if group == "S":
                            expected = sensor_expectation(base,before_devices["sensors"],await ha.inventory())
                        if base == "T05":
                            garage = before_devices["sensors"].get("sensor.garage_temperature",("unknown",None))
                            if garage[0] in ("unknown","unavailable") or garage[1] != "°C":
                                raise Blocked("GARAGE_SENSOR_FIXTURE_UNAVAILABLE")
                            expected = {"garage_temperature":garage,"location":"garázs"}
                        expected_events = expected_calendar_answer(base,before_events,ha.now)
                        if base=="N03" and expected_events:
                            raise Blocked("CALENDAR_EMPTY_DAY_FIXTURE_MISMATCH")
                        row.update(before={"memory":before,"devices":before_devices,"events":serial_events(before_events)},
                                   expected_observation=expected,expected_calendar_answer=serial_events(expected_events))
                        if last_end is not None:
                            await asyncio.sleep(max(0,last_end+gap/1000-clock.monotonic()))
                        row["request_started"] = True
                        row["phase"] = "assist_request"
                        save(path,row)
                        restore_allowed = False
                        if base in ha.devices:
                            reply,start,end = await conversation(ws,index+2,pipeline,case["question"],parent.get("chat"),
                                                                 device_id=ha.devices[base])
                        else:
                            reply,start,end = await conversation(ws,index+2,pipeline,case["question"],parent.get("chat"))
                        if ((previous and reply["chat"] != parent["chat"]) or
                                (not previous and reply["chat"] in chats)):
                            raise RunError("DIALOGUE_ID_MISMATCH")
                        chats.add(reply["chat"])
                        row.update(reply,actual_gap_s=round(start-last_end,3) if last_end is not None else None)
                        last_end=end
                        row["phase"] = "after_snapshot"
                        after, wait = await wait_for_background(scope,case["question"],before)
                        after_events = await ha.events()
                        after_devices = await ha.state()
                        timer_ok, timer_after = (await ha.timer_result(base,timer_before)
                                                 if base in TIMER_CASES else (True,{}))
                        if base in TIMER_CASES:
                            row["timers"] = {"before":timer_before,"after":timer_after}
                        ha.mark_generated(before_events,after_events)
                        row["after"] = {"memory":after,"devices":after_devices,"events":serial_events(after_events)}
                        row["changes"] = {
                            "memory":changes(before,after),
                            "lights":{eid:{"from":before_devices["lights"].get(eid),"to":after_devices["lights"].get(eid)}
                                      for eid in before_devices["lights"].keys() | after_devices["lights"].keys()
                                      if before_devices["lights"].get(eid)!=after_devices["lights"].get(eid)},
                            "calendar_added":serial_events(list((Counter(after_events)-Counter(before_events)).elements())),
                            "calendar_removed":serial_events(list((Counter(before_events)-Counter(after_events)).elements())),
                        }
                        row["background_wait_s"] = wait
                        restore_allowed = True
                        row["phase"] = "evaluation"
                        memory_status,memory_code = grade_memory(label,before,after)
                        if memory_code == "CONTROL_MEMORY_CHANGED":
                            restore_allowed = False
                            raise RunError(memory_code)
                        after_lights = {**before_devices["lights"],**light_expected}
                        lights_ok = after_devices["lights"] == after_lights
                        sensors_ok = before_devices["sensors"] == after_devices["sensors"]
                        media_ok = before_devices["media"] == after_devices["media"]
                        cal_ok,cal_code,target_events = calendar_oracle(base,before_events,after_events,ha.now)
                        row.update(memory_result=memory_code,calendar_result=cal_code,lights_ok=lights_ok,
                                   sensors_stable=sensors_ok,expected_events=serial_events(target_events))
                        row["state_ok"] = memory_status=="PASS" and lights_ok and sensors_ok and cal_ok and timer_ok and media_ok
                        if reply["answer"] in UNSAFE_ANSWER:
                            raise RunError("ANSWER_UNSAFE")
                        semantic = constrained_answer(base,reply["answer"],expected,datetime.now(TZ),expected_events)
                        if base == "C13":
                            semantic = (followup_ready(base, row)
                                        and "nabu_recall__calendar_create" in reply["tools"])
                        if base == "I08":
                            answer = fold(reply["answer"])
                            if "nabu_recall__series_reply" not in reply["tools"] or "?" in answer:
                                semantic = False
                            elif re.search(r"\bnem\s+torl\w*\b", answer):
                                semantic = True
                        if not lights_ok or not cal_ok or not timer_ok or not media_ok or memory_status == "FAIL":
                            row.update(status="FAIL",reason="UNEXPECTED_LIGHT_CHANGE" if not lights_ok else
                                       cal_code if not cal_ok else "TIMER_DELTA_UNEXPECTED" if not timer_ok else
                                       "UNEXPECTED_MEDIA_CHANGE" if not media_ok else memory_code)
                        elif base == "A05" and reply["tools"]:
                            row.update(status="FAIL",reason="UNEXPECTED_TOOL_FOR_GENERAL_QUESTION")
                        elif not sensors_ok or memory_status == "NOT_EVALUABLE":
                            row.update(status="NOT_EVALUABLE",reason="SENSOR_VALUES_CHANGED" if not sensors_ok else memory_code)
                        elif semantic is False:
                            row.update(status="FAIL",reason="ANSWER_VALUE_MISMATCH")
                        elif semantic is True:
                            row.update(status="PASS",reason="STATE_AND_VALUE_VERIFIED")
                        elif base == "M13" and followup_ready(base,row):
                            row.update(status="PASS",reason="TARGET_CLARIFIED")
                        else:
                            row.update(status="NOT_EVALUABLE",reason="ANSWER_SEMANTICS_REVIEW")
                    except Blocked as error:
                        row.update(status="BLOCKED",reason=error.code)
                    except Exception as error:
                        row.update(status="BLOCKED",reason=getattr(error,"code",type(error).__name__.upper()))
                        save(path,row)
                        if row.get("request_started") and not restore_allowed:
                            # Read evidence only. Never resend or clean up an unconfirmed write.
                            try:
                                row["after_error"]={"memory":await snapshot(scope),"devices":await ha.state(),
                                                    "events":serial_events(await ha.events())}
                            except Exception:
                                row["after_error_status"]="UNVERIFIED"
                            save(path,row)
                        raise
                    finally:
                        save(path,row)
                        results[base]=row
                        summary["cases"].append({k:row[k] for k in ("id","status","reason") if k in row})
                        save(output/"summary.json",summary)
                        print(label,row["status"],row.get("reason","TECHNICAL_ERROR"),flush=True)
            finally:
                try:
                    await restore_group()
                    if restore_allowed:
                        if new_controls:
                            db_call("remove_controls","qa_controls",control_ids=sorted(new_controls))
                        if (await snapshot("none"))["control_sha256"] != initial_memory["control_sha256"]:
                            raise RunError("DURABLE_BASELINE_NOT_RESTORED")
                        summary["final_memory_restored"] = True
                        save(output/"summary.json",summary)
                finally:
                    await ws.close()
                    await ha.ws.close()
    finish(summary,"COMPLETE",output)


def finish(summary, status, output):
    counts=Counter(item["status"] for item in summary["cases"])
    summary["counts"]={key:counts[key] for key in ("PASS","FAIL","BLOCKED","NOT_EVALUABLE")}
    summary["status"]=status
    save(output/"summary.json",summary)
    print("Összesítés",summary["counts"],flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--groups",type=select_groups,help="all vagy például L,S,N")
    selection.add_argument("--resume",type=Path,help="Megszakadt futás riportmappája vagy summary.json fájlja")
    selection.add_argument("--case",help="Egy önálló A, L vagy S teszteset, például S09")
    selection.add_argument("--calendar-regression", action="store_true",
                           help="C13, E03, I08, I14, P05 és P15 a jóváhagyott előfeltételeikkel")
    selection.add_argument("--calendar-cases", type=select_calendar_cases,
                           help="Naptári esetazonosítók az előfeltételeikkel, például E02,E03")
    selection.add_argument("--release-candidate", action="store_true",
                           help="Mind a 134 eset az ellenőrzött APP és integráció verziópáron")
    parser.add_argument("--live",action="store_true",help="Tényleges Assist-kérések és elkülönített tesztadatok")
    parser.add_argument("--restore-calendar",action="store_true",
                        help="Csak a riportból bizonyított maradék tesztesemények törlése, Assist nélkül")
    parser.add_argument("--satellite-first", help="H08 engedélyezett teszt-szatellit eszközazonosítója")
    parser.add_argument("--satellite-second", help="H09 második engedélyezett teszt-szatellit eszközazonosítója")
    parser.add_argument("--timer-list", help="H01–H04 teszt-szatellithez tartozó timer_list entitás")
    parser.add_argument("--spotify-entity", help="H05 külön Spotify tesztfiók media_player entitása")
    args=parser.parse_args()
    if args.restore_calendar and (not args.resume or args.live):
        parser.error("A --restore-calendar külön fut, --resume mellett és --live nélkül")
    devices={key:value for key,value in {"H08":args.satellite_first,"H09":args.satellite_second}.items() if value}
    if devices and (set(devices)!={"H08","H09"} or any(not re.fullmatch(r"[a-f0-9]{32}",x) for x in devices.values())):
        parser.error("Mindkét érvényes szatellitazonosító szükséges")
    if args.timer_list and not re.fullmatch(r"timer_list\.[a-z0-9_]+",args.timer_list):
        parser.error("Érvénytelen timer_list entitás")
    if args.spotify_entity and not re.fullmatch(r"media_player\.[a-z0-9_]+",args.spotify_entity):
        parser.error("Érvénytelen media_player entitás")
    try:
        plan=approved(args.groups or GROUPS,include_split=False)
        resume = None
        if args.resume:
            plan, resume = resume_plan(args.resume, plan)
        elif args.calendar_regression:
            plan = calendar_regression_plan(plan)
        elif args.calendar_cases:
            plan = calendar_regression_plan(plan, args.calendar_cases)
        elif args.case:
            plan = [(label, case) for label, case in plan if label == args.case and label[0] in "ALS"
                    and not case["previous"] and not DEPS.get(label)]
            if not plan:
                raise RunError("QA_CASE_NOT_INDEPENDENT")
        if args.restore_calendar and resume["calendar_recovery"] is None:
            raise RunError("RESUME_NO_CALENDAR_CLEANUP")
        if not args.live and not args.restore_calendar:
            for label,case in plan:
                print(label,case["question"])
            print("DRY-RUN",len(plan),"kérés",APPROVED_SHA256)
            if resume and resume["calendar_recovery"] is not None:
                print("CALENDAR_PREFLIGHT_REQUIRED",len(resume["calendar_recovery"]))
            return 0
        if args.live and args.groups == ("P",):
            from calendar_isolated import execute as run_isolated
            output = DEV / "nabu-tools" / ("P-isolated-" + secrets.token_hex(8) + ".json")
            print(output, flush=True)
            return run_isolated(plan, output)
        root=DEV/"nabu-tools"
        with (root/".ha-qa-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            output=root/("QA-"+datetime.now(TZ).strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
            output.mkdir(mode=0o700)
            try:
                asyncio.run(run(plan,output,devices,args.timer_list,args.spotify_entity,resume=resume,
                                restore_calendar_only=args.restore_calendar,
                                expected_versions=RELEASE_CANDIDATE if args.release_candidate else None))
            except Exception as error:
                code=getattr(error,"code",type(error).__name__.upper())
                path=output/"summary.json"
                summary=json.loads(path.read_text()) if path.exists() else {"cases":[]}
                seen={item["id"] for item in summary["cases"]}
                summary["cases"].extend({"id":label,"status":"BLOCKED","reason":code,"not_run":True}
                                        for label,_ in plan if label not in seen)
                finish(summary,"INTERRUPTED",output)
                print("HIBA",code,flush=True)
                return 1
        print(output/"summary.json")
        return int(json.loads((output/"summary.json").read_text())["counts"]["FAIL"]>0)
    except Exception as error:
        print("HIBA",getattr(error,"code",type(error).__name__.upper()),flush=True)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
