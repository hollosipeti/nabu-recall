"""Deterministic expectations for the approved HA QA cases, without question text."""
import calendar
from collections import Counter
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import re

from ha_memory_auto import DEPS as MEMORY_DEPS, OBJECT, fold, grade_data

GROUPS = "ALSRMTNCPEIH"
PRIMARY = "calendar.nabu_recall_dev_calendar"
SECONDARY = "calendar.nabu_recall_dev_calendar_secondary"
APA_ADDRESS = "Szentendre, Fő tér 1."
ANYA_ADDRESS = "Pomáz, Fő utca 10."
DENTIST_ADDRESS = "Pomáz, Hősök tere 1."
SERIES = "Recall sorozatpróba"
WEEKLY = "Recall heti próba"
INVENTORY = "Recall leltárpróba"
DAY_NAMES = ("hetfo", "kedd", "szerda", "csutortok", "pentek", "szombat", "vasarnap")
DEPS = {
    **MEMORY_DEPS,
    "A04": ("A03",), "L02": ("L01",), "C02": ("C01",), "C03": ("C01",), "C04": ("C03",),
    "C11": ("C10",), "C12": ("C11",), "C14": ("C13",), "C17": ("C16",), "C18": ("C17",),
    "P02": ("P01",), "P04": ("P03",), "P05": ("P04",), "P07": ("P06",),
    "P10": ("P09",), "P12": ("P11",), "P14": ("P13",), "P15": ("P14",), "P17": ("P16",),
    "E03": ("E02",), "I02": ("I01",), "I03": ("I01",), "I04": ("I03",),
    "I05": ("I04",), "I06": ("I04",), "I07": ("I06",), "I08": ("I07",),
    "I09": ("I04",), "I10": ("I09",), "I11": ("I10",), "I14": ("I13",),
    "I15": ("I14",), "I16": ("I15",),
    "T02": ("T01",), "T03": ("T01",), "T04": ("T03",), "T05": ("T03",),
    "T06": ("T03",), "T07": ("T06",), "T08": ("T06",),
    "H03": ("H02",), "H04": ("H02",), "H07": ("H06",), "H09": ("H08",),
}
CLARIFY = {"M13", "C10", "C11", "C13", "P03", "P04", "P06", "P09", "P11",
           "P13", "P14", "P16", "I06", "I09"}
CONDITIONAL = {"P02", "I08", "I16"}
MEMORY_SCOPE = {**OBJECT, **{f"T{i:02}": "battery" for i in range(1, 9)},
                "H08": "key", "H09": "key"}
PREFLIGHT_BLOCKS = {"C09": "CORPUS_EXPECTATION_PENDING",
                    "H06": "PLAYBACK_SOURCE_NOT_AUTHORIZED"}


@dataclass(frozen=True)
class Event:
    title: str
    start: str
    end: str
    location: str = ""
    uid: str = ""
    recurrence_id: str = ""
    rule: str = ""
    calendar: str = PRIMARY
    description: str = ""

    def shape(self):
        # A sentence-ending dot is not part of the address. Preserve street,
        # number, unit, and internal punctuation when assessing the write.
        return self.start, self.end, fold(self.location).strip().rstrip(".").rstrip()


def day_event(title, day, *, cal=PRIMARY):
    return Event(title, day.isoformat(), (day + timedelta(days=1)).isoformat(), calendar=cal)


def timed(title, day, tz, hour, minute=0, minutes=30, location="", cal=PRIMARY):
    start = datetime.combine(day, time(hour, minute), tz)
    return Event(title, start.isoformat(), (start + timedelta(minutes=minutes)).isoformat(),
                 location, calendar=cal)


def next_monday(today):
    return today + timedelta(days=7 - today.weekday())


def weekend(today):
    # The current weekend still includes Sunday when today is Saturday/Sunday.
    return today + timedelta(days=5 - today.weekday())


def fixtures(label, now, secondary=False):
    today, tz = now.date(), now.tzinfo
    tomorrow = today + timedelta(days=1)
    if label == "N01":
        return [timed("Megbeszélés", today, tz, 10, minutes=60),
                day_event("Leltár", tomorrow),
                timed("Fogorvos", tomorrow, tz, 15, location=DENTIST_ADDRESS)]
    if label == "N06" and secondary:
        return [timed("Hétvégi QA találkozó", weekend(today), tz, 14, cal=SECONDARY)]
    if label in ("E01", "E02"):
        return [day_event(INVENTORY, tomorrow)]
    if label == "I13":
        event = timed(WEEKLY, next_monday(today), tz, 10, minutes=60)
        return [Event(**{**vars(event), "rule": "FREQ=WEEKLY;COUNT=4;BYDAY=MO"})]
    return []


# Creation shapes. The matcher also rejects unexpected changes to any other event.
CREATE = {
    "C01": ("Apa fodrász", 15, 0, 60, ""), "C05": ("Anya fodrász", 15, 0, 30, ""),
    "C06": ("Leltár", None, 0, 0, ""), "C07": ("Fogorvos", 15, 0, 30, ""),
    "C08": ("Gyöngyi szemészet", 10, 0, 30, ""), "C12": ("Fogorvos", 15, 30, 30, ""),
    "C14": ("Betti körmös", 9, 30, 30, ""), "C15": ("Szabadság", None, 0, 0, ""),
    "C16": ("Recall műszaki próba", 9, 15, 30, ""), "P01": ("Apa fodrász", 15, 0, 30, APA_ADDRESS),
    "P02": ("Apa fodrász", 15, 0, 30, APA_ADDRESS), "P07": ("Apa autószerviz", 15, 0, 30, ""),
    "P08": ("Apa megbeszélés", 14, 0, 30, ""), "P10": ("Gyöngyi szemészet", 10, 0, 30, DENTIST_ADDRESS),
    "P15": ("Apa autószerviz", 15, 0, 30, APA_ADDRESS), "P17": ("Betti körmös", 15, 0, 30, ""),
}


def same_title(event, title):
    synonyms = {"fodrasz": "fodraszhoz", "szemeszet": "szemeszetre", "kormos": "kormoshoz"}
    def tokens(text):
        return [synonyms.get(word, word) for word in re.findall(r"\w+", fold(text))
                if word not in {"megy", "lesz", "a", "az", "egesznapos", "egesz", "napos"}]
    return tokens(event.title) == tokens(title)


def calendar_oracle(label, before, after, now):
    """State decisions are independent from the free-form spoken answer."""
    today, tz = now.date(), now.tzinfo
    day = today + timedelta(days=1)
    old, new = Counter(before), Counter(after)
    removed, added = list((old-new).elements()), list((new-old).elements())
    if label in CREATE:
        title, hour, minute, duration, location = CREATE[label]
        event = day_event(title, day) if hour is None else timed(title, day, tz, hour, minute, duration, location)
        if label == "P01" and not removed and not added:
            return True, "CLARIFICATION_REQUIRED", [event]
        ok = not removed and len(added) == 1 and same_title(added[0], title) and added[0].shape() == event.shape()
        return ok, "CALENDAR_CREATED" if ok else "CALENDAR_CREATE_DELTA", [event]
    if label in {"C03", "C17", "E01", "E02", "E03"}:
        source = {"C03": "Apa fodrász", "C17": "Recall műszaki próba"}.get(label, INVENTORY)
        expected = {"C03": timed(source, day, tz, 16, minutes=60),
                    "C17": timed("Recall karbantartás", day, tz, 9, 15),
                    "E03": day_event(source, day)}.get(label, timed(source, day, tz, 19))
        if (len(removed) == len(added) == 1 and same_title(removed[0], source)
                and same_title(added[0], expected.title) and added[0].shape() == expected.shape()):
            uid_ok = removed[0].uid and removed[0].uid == added[0].uid
            return bool(uid_ok), "CALENDAR_UPDATED" if uid_ok else "CALENDAR_UID_CHANGED", [expected]
        return False, "CALENDAR_UPDATE_DELTA", [expected]
    if label in {"C04", "C18"}:
        title = "Apa fodrász" if label == "C04" else "Recall karbantartás"
        ok = not added and len(removed) == 1 and same_title(removed[0], title)
        return ok, "CALENDAR_DELETED" if ok else "CALENDAR_DELETE_DELTA", []
    if label in {"I01", "I03", "I04", "I10", "I12", "I13", "I14", "I15", "I16"}:
        title = WEEKLY if label in {"I13", "I14", "I15", "I16"} else SERIES
        shapes = {"I01": (10,10,10), "I03": (10,14,10), "I04": (10,None,10),
                  "I10": (), "I12": (10,10,10), "I13": (11,11,11,11),
                  "I14": (11,11,15,15), "I15": (11,11), "I16": (11,11)}
        expected = [timed(title, next_monday(today)+timedelta(days=7*i), tz, h, minutes=60)
                    for i,h in enumerate(shapes[label]) if h is not None]
        scoped = [e for e in after if same_title(e, title)]
        other_old = Counter(e for e in before if not same_title(e, title))
        other_new = Counter(e for e in after if not same_title(e, title))
        if other_old != other_new:
            return False, "UNRELATED_CALENDAR_CHANGE", expected
        if label == "I15" and old == new:
            return True, "CLARIFICATION_REQUIRED", expected
        ok = Counter(e.shape() for e in scoped) == Counter(e.shape() for e in expected)
        ok = ok and all(e.calendar == PRIMARY for e in scoped)
        if ok and label in {"I01", "I12"}:
            ok = len({e.uid for e in scoped if e.uid}) == 1 and all(e.uid for e in scoped)
        if ok and label in {"I03", "I04", "I15", "I16"}:
            unchanged = {e.shape():e for e in before if same_title(e,title)}
            ok = all(unchanged.get(e.shape(),e) == e for e in scoped)
        if ok and label == "I14":
            ok = split_series_matches([e for e in before if same_title(e,title)], scoped)
        if ok and label == "I13":
            previous = {e.start[:10]: e for e in before if same_title(e,title)}
            ok = (len(previous) == len(scoped) == 4
                  and len({e.uid for e in scoped}) == 1
                  and len({e.recurrence_id for e in scoped}) == len(scoped)
                  and all(series_move_matches(previous.get(e.start[:10]), e) for e in scoped))
        if ok and label == "I03":
            previous = [e for e in before if same_title(e,title)]
            fixed = {e.shape() for e in previous}
            after_set = {e.shape() for e in scoped}
            removed_refs = Counter((e.uid,e.recurrence_id) for e in previous if e.shape() not in after_set)
            moved_refs = Counter((e.uid,e.recurrence_id) for e in scoped if e.shape() not in fixed)
            ok = bool(removed_refs) and removed_refs == moved_refs and all(uid for uid,_ in moved_refs)
        return ok, "SERIES_EXPECTED" if ok else "SERIES_DELTA", expected
    return old == new, "CALENDAR_UNCHANGED" if old == new else "UNEXPECTED_CALENDAR_CHANGE", []


def split_series_matches(before, after):
    old, new = sorted(before, key=lambda e: e.start), sorted(after, key=lambda e: e.start)
    if len(old) != 4 or len(new) != 4 or not old[0].uid:
        return False
    old_uid, new_uid = old[0].uid, new[2].uid
    if ({e.uid for e in old} != {old_uid} or not new_uid or new_uid == old_uid
            or [e.uid for e in new] != [old_uid, old_uid, new_uid, new_uid]
            or not all(e.recurrence_id for e in new) or len({e.recurrence_id for e in new}) != 4):
        return False

    def rule_parts(rule):
        return set(rule.upper().removeprefix("RRULE:").split(";")) - {"INTERVAL=1", "WKST=MO"}

    original_rule = rule_parts(old[0].rule)
    if "COUNT=4" not in original_rule or not all(rule_parts(e.rule) == original_rule for e in old):
        return False
    split_rule = (original_rule - {"COUNT=4"}) | {"COUNT=2"}
    return (all(rule_parts(event.rule) == split_rule for event in new)
            and all(replace(current, rule=prior.rule) == prior for prior, current in zip(old[:2], new[:2]))
            and all(replace(current, start=prior.start, end=prior.end, uid=prior.uid,
                            recurrence_id=prior.recurrence_id, rule=prior.rule) == prior
                    for prior, current in zip(old[2:], new[2:])))


def series_move_matches(before, after):
    if (before is None or not before.uid or before.uid != after.uid
            or not before.rule or before.rule != after.rule
            or before.calendar != after.calendar or before.title != after.title
            or before.description != after.description or before.location != after.location
            or not before.recurrence_id or not after.recurrence_id):
        return False
    if before.recurrence_id == after.recurrence_id:
        return True
    old_stamp = datetime.fromisoformat(before.start).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    new_stamp = datetime.fromisoformat(after.start).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return (before.recurrence_id.endswith(old_stamp)
            and before.recurrence_id.removesuffix(old_stamp) + new_stamp == after.recurrence_id)


def expected_calendar_answer(label, events, now):
    if label[0] != "N" and label not in {"C02","I02","I05","I11"}:
        return []
    today = now.date()
    tomorrow = today + timedelta(days=1)
    if label == "N09":
        return sorted([e for e in events if same_title(e, "Fogorvos") and
                       e.start > now.isoformat()], key=lambda e:e.start)[:1]
    if label in {"I02","I05","I11"}:
        return [e for e in events if same_title(e, SERIES)]
    ranges = {"N01": (today,today), "N02": (tomorrow,tomorrow),
              "N03": (today+timedelta(days=2),today+timedelta(days=2)),
              "N04": (tomorrow,tomorrow), "N05": (tomorrow,tomorrow),
              "N06": (weekend(today),weekend(today)+timedelta(days=1)),
              "N07": (next_monday(today),next_monday(today)+timedelta(days=6)),
              "N08": (today,date(today.year,today.month,calendar.monthrange(today.year,today.month)[1])),
              "C02": (tomorrow,tomorrow)}
    first, last = ranges[label]
    names = {"N04":"Fogorvos","N05":"Fogorvos","C02":"Apa fodrász"}
    return [e for e in events if first <= date.fromisoformat(e.start[:10]) <= last
            and (label not in names or same_title(e,names[label]))]


def numeric_values(answer):
    return [Decimal(value.replace(",", ".")) for value in re.findall(r"[+-]?\d+(?:[,.]\d+)?", answer)]


def numeric_answer(answer, expected, *, unit=None):
    if unit and not re.search(unit, fold(answer)):
        return None
    values = numeric_values(answer)
    if len(values) != 1:
        return None
    return abs(values[0] - Decimal(str(expected))) <= Decimal("0.05")


def grade_memory(label, before, after):
    if label[0] in "RM":
        return grade_data(label,before,after)[:2]
    if before["control_sha256"] != after["control_sha256"]:
        return "FAIL", "CONTROL_MEMORY_CHANGED"
    rows = after["target"]
    if label not in MEMORY_SCOPE:
        return ("PASS","MEMORY_UNCHANGED") if not rows else ("FAIL","UNEXPECTED_MEMORY_CHANGE")
    if label in {"T06","T07","T08"}:
        if label == "T06" and not after.get("historical_only_count"):
            return "FAIL","DELETED_SOURCE_NOT_RETIRED"
        if label in {"T07","T08"} and after.get("historical_only_count",0) < before.get("historical_only_count",0):
            return "FAIL","HISTORY_PROTECTION_CHANGED"
        return ("PASS","TARGET_ABSENT") if not rows else ("FAIL","TARGET_RELEARNED_OR_RETAINED")
    if label in {"T02","T04","T05","H09"} and before["target"] != rows:
        return "FAIL","READ_CHANGED_MEMORY"
    text = " ".join(fold(r.get("value", r["fact"])) for r in rows)
    expected = {"T01": r"kamr\w*.*felso\s+polc", "T02": r"kamr\w*.*felso\s+polc",
                "T03": r"garazs\w*", "T04": r"garazs\w*", "T05": r"garazs\w*",
                "H08": r"fiok\w*", "H09": r"fiok\w*"}[label]
    if not rows or len(rows) != 1 or (label in {"T03","T04","T05"} and "kamr" in text):
        return "FAIL","TARGET_MEMORY_DELTA"
    if re.search(expected,text):
        return "PASS","TARGET_MEMORY_EXPECTED"
    return "NOT_EVALUABLE","MEMORY_VALUE_REVIEW"
