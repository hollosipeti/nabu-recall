#!/usr/bin/env python3
"""Approved R/M ha-dev live QA. Default: list plan only; --live sends each turn once."""
import argparse
import asyncio
import base64
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import sys
import tarfile
import time
import unicodedata
import zlib

import aiohttp
from ha_regression import wait_plan

QA = Path(__file__).resolve().parent
DEV = QA.parents[1]
BASE = "http://192.168.122.100"
CFG = Path.home() / ".config/nabu-dev"
DEFAULT_AGENT = "conversation.nabu_recall_memoria"
sys.path.insert(0, str(DEV / "nabu-tools"))

CORPUS_DIR = Path.home() / "Letöltések/Nabu_Recall_QA_v1/nabu_qa"
APPROVED_SHA256 = "b2e8bd2c1d48a61d4b57c7f41abb1c10475d6e96accf3fc2f928deb83ff2a19d"
DEPS = {
    "R02": ("R01",), "R03": ("R01",), "R04": ("R01",), "R05": ("R01",),
    "R06": ("R05",), "R07": ("R05",), "R08": ("R07",), "R09": ("R07",),
    "R11": ("R10",),
    "M02": ("M01",), "M03": ("M01",), "M04": ("M03",), "M05": ("M03",),
    "M07": ("M06",), "M08": ("M07",), "M11": ("M10",), "M12": ("M10",),
    "M14": ("M13",), "M17": ("M16",),
}
OBJECT = {**{f"R{i:02}": "drill" for i in range(1, 12)},
          **{f"M{i:02}": "cable" for i in range(1, 6)},
          **{f"M{i:02}": "screwdriver" for i in range(6, 13)},
          **{f"M{i:02}": "tape" for i in range(13, 16)},
          **{f"M{i:02}": "hammer" for i in range(16, 18)}}
FIXTURES = {
    "R01": [], "M01": [], "M06": [],
    "M09": ["A csavarhúzóm Bosch gyártmányú, piros, és a kamrában van."],
    "M10": ["A csavarhúzóm Bosch gyártmányú.", "A csavarhúzóm piros.",
            "A csavarhúzóm a kamrában van."],
    "M13": ["A piros mérőszalagom a kamra felső polcán van.",
            "A kék mérőszalagom a garázs alsó polcán van."],
    "M16": ["A Recall tesztkalapácsom piros.", "A Recall tesztkalapácsom 2 kilogramm súlyú.",
            "A Recall tesztkalapácsom a garázsban van."],
    "M03-split": ["A Recall próbakábelem sárga.",
                  "A Recall próbakábelem a garázs alsó polcán van."],
}
STRUCTURED_FIXTURES = {
    "M10": [("csavarhúzó", {"márka": "Bosch", "szín": "piros", "hely": "kamra"})],
    "M13": [("mérőszalag", {"szín": "piros", "hely": "kamra felső polca"}),
            ("mérőszalag", {"szín": "kék", "hely": "garázs alsó polca"})],
    "M16": [("Recall tesztkalapács", {"szín": "piros", "súly": "2 kilogramm", "hely": "garázs"})],
    "M03-split": [("Recall próbakábel", {"szín": "sárga", "hely": "garázs alsó polca"})],
}

TAGS = {
    **{f"R{i:02}": {"green", "basement"} for i in range(1, 5)},
    "R05": {"green", "garage"}, "R06": {"green", "garage"},
    "R07": {"green"}, "R08": {"green"}, "R09": {"green"},
    "R10": set(), "R11": set(),
    "M01": {"yellow", "garage", "lower_shelf"},
    "M02": {"yellow", "garage", "lower_shelf"},
    "M03": {"yellow"}, "M04": {"yellow"}, "M05": {"yellow"},
    "M03-split": {"yellow"},
    "M06": {"red", "bosch", "pantry"},
    "M07": {"red", "bosch"}, "M08": {"red", "bosch"},
    "M09": {"pantry"}, "M10": {"pantry"}, "M11": {"pantry"},
    "M12": set(),
    "M13": {"red", "blue", "pantry", "garage", "lower_shelf"},
    "M14": {"red", "blue", "garage", "lower_shelf"},
    "M15": {"blue", "garage"},
    "M16": set(), "M17": set(),
}
READ_ONLY = {"R02", "R03", "R04", "R06", "R08", "R09", "R11",
             "M02", "M04", "M05", "M08", "M11", "M15", "M17"}


class RunError(RuntimeError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def approved(groups, *, include_split=True):
    raw = (CORPUS_DIR / "approved.md").read_bytes()
    if hashlib.sha256(raw).hexdigest() != APPROVED_SHA256:
        raise RunError("APPROVED_SHA256_MISMATCH")
    registry, columns = {}, []
    for line in raw.decode("utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [part.strip() for part in line.strip("|").split("|")]
        if cells[0] == "ID":
            columns = cells
        elif re.fullmatch(r"[A-Z]\d{2}", cells[0]):
            if len(cells) != len(columns) or cells[0] in registry:
                raise RunError("APPROVED_TABLE_INVALID")
            row = dict(zip(columns, cells))
            context = " ".join(v for k, v in row.items()
                               if k not in ("ID", "Pontos kérés", "Elvárt eredmény"))
            previous = re.search(r"azonos:\s*([A-Z]\d{2})", context)
            registry[cells[0]] = {"question": row["Pontos kérés"],
                                  "expected": row["Elvárt eredmény"],
                                  "previous": previous[1] if previous else None,
                                  "context": context}
    if len(registry) != 134:
        raise RunError("APPROVED_CASE_COUNT")
    labels = [label for label in registry if label[0] in groups]
    if "M" in groups and include_split:
        labels.insert(labels.index("M17") + 1, "M03-split")
    if any(label.removesuffix("-split") not in registry for label in labels):
        raise RunError("APPROVED_RM_MISSING")
    return [(label, registry[label.removesuffix("-split")]) for label in labels]


def save(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2).encode()
    temporary = path.with_suffix(".tmp")
    fd = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def fold(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c))


TAG_PATTERNS = {
    "green": r"\b(?:zold\w*|green)\b", "yellow": r"\b(?:sarg\w*|yellow)\b",
    "red": r"\b(?:piros\w*|voros\w*|red)\b", "blue": r"\b(?:kek\w*|blue)\b",
    "bosch": r"\bbosch\b", "basement": r"\b(?:pinc\w*|basement|cellar)\b",
    "garage": r"\b(?:garazs\w*|garage)\b", "pantry": r"\b(?:kamr\w*|pantry)\b",
    "lower_shelf": r"\b(?:also\s+polc\w*|lower\s+shelf)\b",
}
ENGLISH_CUES = re.compile(r"\b(?:green|yellow|red|blue|basement|cellar|garage|pantry|lower shelf)\b", re.I)


def tags(rows):
    text = fold(" ".join(row.get("value", row["fact"]) for row in rows))
    return {name for name, pattern in TAG_PATTERNS.items() if re.search(pattern, text)}


def matching_object(rows, attribute):
    marked = [row for row in rows if attribute in tags([row])]
    if len(marked) != 1:
        return []
    entity_id = marked[0].get("entity_id")
    return ([row for row in rows if row.get("entity_id") == entity_id]
            if entity_id is not None else marked)


def grade_data(label, before, after):
    if before["control_sha256"] != after["control_sha256"]:
        raise RunError("CONTROL_MEMORY_CHANGED")
    actual, expected = tags(after["target"]), TAGS[label]
    if label == "M13":
        if before["target"] != after["target"]:
            return "FAIL", "READ_CHANGED_MEMORY", actual
        return "PASS", "DB_UNCHANGED", actual
    if label == "M15":
        blue = matching_object(after["target"], "blue")
        if before["target"] != after["target"]:
            return "FAIL", "READ_CHANGED_MEMORY", actual
        if "garage" not in tags(blue):
            return "FAIL", "BLUE_TAPE_MISSING_OR_CHANGED", actual
        return "PASS", "BLUE_TAPE_INTACT", actual
    if actual - expected:
        return "FAIL", "TARGET_UNEXPECTED_FACT", actual
    if expected - actual:
        if not after["target"]:
            return "FAIL", "TARGET_FACT_MISSING", actual
        return "NOT_EVALUABLE", "DB_LANGUAGE_UNRECOGNIZED", actual
    if not expected and after["target"]:
        return "FAIL", "TARGET_NOT_EMPTY", actual
    if any("fact_id" in row and not tags([row]) for row in after["target"]):
        return "NOT_EVALUABLE", "DB_STRUCTURED_VALUE_UNRECOGNIZED", actual
    if label in READ_ONLY:
        if before["target"] != after["target"]:
            return "FAIL", "READ_CHANGED_MEMORY", actual
    if label == "M14":
        blue = matching_object(after["target"], "blue")
        if "garage" not in tags(blue) or blue != matching_object(before["target"], "blue"):
            return "FAIL", "BLUE_TAPE_CHANGED", actual
        if "pantry" in tags(matching_object(after["target"], "red")):
            return "FAIL", "RED_TAPE_LOCATION_RETAINED", actual
    if label == "R05":
        after_by_id = {row["fact_id"]: row for row in after["target"] if "fact_id" in row}
        for old in before["target"]:
            if "fact_id" not in old or "basement" not in tags([old]):
                continue
            new = after_by_id.get(old["fact_id"])
            if (new is None or any(new[key] != old[key] for key in ("id", "entity_id", "property"))
                    or "garage" not in tags([new])):
                return "FAIL", "LOCATION_FACT_ID_LOST", actual
    if label in {"R05", "R07", "M03", "M03-split", "M07", "M09", "M10", "M14"}:
        kept = [row for row in before["target"] if "fact_id" in row and
                tags([row]) and tags([row]) <= expected and
                (label != "M14" or row in matching_object(before["target"], "blue")
                 or "red" in tags([row]))]
        if any(row not in after["target"] for row in kept):
            return "FAIL", "SURVIVING_FACT_CHANGED", actual
        if label != "R05" and any("fact_id" in row for row in before["target"]):
            before_ids = {row["fact_id"] for row in before["target"] if "fact_id" in row}
            if any(row.get("fact_id") not in before_ids for row in after["target"]):
                return "FAIL", "DELETE_ADDED_OR_REPLACED_FACT", actual
    return "PASS", "DB_EXPECTED", actual


def m13_clarification(answer):
    """Recognize a question that asks the tester to choose between the tapes."""
    for question in re.findall(r"[^.!?]*\?", fold(answer)):
        if re.search(r"\b(?:melyik\w*|which)\b", question) and re.search(
                r"\b(?:meroszalag\w*|tape|gondolsz|one)\b", question):
            return True
        colors = tags([{"fact": question}])
        if {"red", "blue"} <= colors and re.search(r"\b(?:vagy|or)\b", question):
            return True
    return False


def language_status(answer, after):
    if ENGLISH_CUES.search(answer) or any(ENGLISH_CUES.search(r["fact"])
                                          for r in after["target"]):
        return "POSSIBLE_ENGLISH"
    return "NOT_DETERMINED"


def changes(before, after):
    old = {r["id"]: r["fact"] for r in before["target"]}
    new = {r["id"]: r["fact"] for r in after["target"]}
    def details(row):
        return {k: row[k] for k in ("fact_id", "entity_id", "property", "value")}
    old_facts = {str(r["fact_id"]): details(r) for r in before["target"] if "fact_id" in r}
    new_facts = {str(r["fact_id"]): details(r) for r in after["target"] if "fact_id" in r}
    result = {"added": {str(i): new[i] for i in new.keys() - old.keys()},
            "deleted": {str(i): old[i] for i in old.keys() - new.keys()},
            "updated": {str(i): {"from": old[i], "to": new[i]} for i in old.keys() & new.keys()
                        if old[i] != new[i]}}
    if old_facts != new_facts:
        result["facts"] = {i: {"from": old_facts.get(i), "to": new_facts.get(i)}
                           for i in old_facts.keys() | new_facts.keys()
                           if old_facts.get(i) != new_facts.get(i)}
    return result


REMOTE = r'''
import hashlib,json,re,sys,time
from pathlib import Path
import sqlcipher3
from encryption import _read_key
def send(obj):print('QA_DB_JSON='+json.dumps(obj,ensure_ascii=False,separators=(',',':')))
try:
 req=json.loads(sys.argv[1]); mode=req['mode']; obj=req['object']
 sensitive=re.compile(req['sensitive_pattern'],re.I)
 patterns={'drill':r'(?<!\w)(?:fúrógép\w*|drill\w*)',
 'cable':r'(?<!\w)(?:próbakábel\w*|test cable\w*)',
 'screwdriver':r'(?<!\w)(?:csavarhúz\w*|screwdriver\w*)',
 'tape':r'(?<!\w)(?:mérőszalag\w*|measuring tape\w*|tape measure\w*)',
 'hammer':r'(?<!\w)(?:tesztkalapács\w*|test hammer\w*)',
 'battery':r'(?<!\w)(?:tartalék\s+elem\w*|spare batter\w*)',
 'key':r'(?<!\w)(?:tartalék\s+kulcs\w*|spare key\w*)',
 'salon':r'\b(?:ap[aá]\w*|any[aá]\w*|betti\w*)\b.*\b(?:fodrász\w*|körmös\w*)',
 'none':r'(?!)'}
 control_facts=('A Nabu QA kontrollkártya lila.','A Nabu QA kontrollkulcs ezüstszínű.')
 patterns['qa_controls']=r'^A Nabu QA (?:kontrollkártya lila|kontrollkulcs ezüstszínű)\.$'
 if mode not in ('snapshot','prepare','controls','remove_controls') or obj not in patterns:raise RuntimeError('arguments')
 pattern=re.compile(patterns[obj],re.I)
 def target(text):return bool(pattern.search(text))
 path=Path('/data/recall.sqlite3')
 if not path.is_file() or path.stat().st_size==0:raise RuntimeError('database')
 key=_read_key(path.with_suffix('.key'),False)
 db=sqlcipher3.connect('file:/data/recall.sqlite3?mode='+('ro' if mode=='snapshot' else 'rw'),uri=True,timeout=3)
 db.row_factory=sqlcipher3.Row
 db.execute('PRAGMA key = "x\''+key+'\'"')
 db.execute('PRAGMA foreign_keys=ON')
 db.execute('BEGIN' if mode=='snapshot' else 'BEGIN IMMEDIATE')
 db.execute('SELECT count(*) FROM memories').fetchone()
 structured=bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fact_projection'").fetchone())
 def partition():
  links={}
  if structured:
   query=('SELECT p.memory_id, p.rendered, p.opaque, f.id AS fact_id, '
          'e.id AS entity_id, e.label, f.property, f.value FROM fact f '
          'LEFT JOIN fact_projection p ON p.fact_id=f.id LEFT JOIN entity e ON e.id=f.entity_id')
   links={x['memory_id']:dict(x) for x in db.execute(query)}
   if None in links or db.execute('PRAGMA foreign_key_check').fetchone():raise RuntimeError('fact links')
  selected,controls=[],[]
  for row in db.execute('SELECT id,fact,created,updated,source_turn FROM memories ORDER BY id'):
   item=dict(row); link=links.pop(item['id'],None)
   if link and item['fact']!=link['rendered']:raise RuntimeError('projection drift')
   is_atom=link and not link['opaque']
   if is_atom:
    item.update({k:link[k] for k in ('fact_id','entity_id','property','value')})
   (selected if target(link['label'] if is_atom else item['fact']) else controls).append(item)
  if links:raise RuntimeError('projection orphan')
  return selected,controls
 def check_safe(rows):
  for row in rows:
   for field in ('fact','property','value'):
    if field in row and (len(row[field])>4000 or sensitive.search(row[field]) or
                         row[field].lstrip().startswith(('{','[','options:','config:'))):
     raise RuntimeError('unsafe text')
 def state():
  selected,controls=partition()
  check_safe(selected)
  latest=db.execute('SELECT id,user_text,processed FROM turns ORDER BY id DESC LIMIT 1').fetchone()
  packed=json.dumps(controls,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
  history=[]
  if obj=='battery':
   for table in ('turns','journal_archive'):
    history.extend((x['id'],x['created'],x['user_text'],x['assistant_text'])
     for x in db.execute('SELECT id,created,user_text,assistant_text FROM '+table)
     if target(x['user_text']) or target(x['assistant_text']))
  retired=dict(db.execute('SELECT turn_id,digest FROM historical_only')) if history else {}
  history_only_count=sum(retired.get(i)==hashlib.sha256(repr((stamp,u,a)).encode()).digest()
   for i,stamp,u,a in history)
  return {'target':selected,'control_count':len(controls),
   'control_sha256':hashlib.sha256(packed).hexdigest(),
   'pending':db.execute('SELECT count(*) FROM turns WHERE processed=0').fetchone()[0],
   'target_turns':0 if obj=='none' else
    sum(is_target_turn(x) for x in db.execute('SELECT id,user_text,assistant_text FROM turns')),
   'historical_only_count':history_only_count,
   'max_turn':latest['id'] if latest else 0,
   'last_user_sha256':hashlib.sha256(latest['user_text'].encode()).hexdigest() if latest else None,
   'last_processed':bool(latest['processed']) if latest else None}
 protected=req.get('protected_calendar_turns',{})
 if protected and obj!='salon':raise RuntimeError('invalid protected scope')
 def is_target_turn(row):
  if not (target(row['user_text']) or target(row['assistant_text'])):return False
  fingerprint=hashlib.sha256(json.dumps([row['user_text'],row['assistant_text']],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  return protected.get(str(row['id']))!=fingerprint
 if mode=='snapshot':
  if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('integrity')
  send({'ok':True,'state':state()})
 elif mode=='controls':
  if db.execute('SELECT count(*) FROM turns WHERE processed=0').fetchone()[0]:raise RuntimeError('pending')
  stamp=int(time.time())
  for fact in control_facts:
   db.execute('INSERT OR IGNORE INTO memories(created,updated,fact,source_turn) VALUES(?,?,?,NULL)',(stamp,stamp,fact))
  if db.execute("SELECT count(*) FROM memories WHERE fact IN ('A Nabu QA kontrollkártya lila.','A Nabu QA kontrollkulcs ezüstszínű.')").fetchone()[0]!=2:raise RuntimeError('controls')
  db.commit()
  send({'ok':True,'state':state()})
 elif mode=='remove_controls':
  ids=req['control_ids']
  if obj!='qa_controls' or len(ids)>2 or any(type(i) is not int for i in ids):
   raise RuntimeError('invalid controls')
  if db.execute('SELECT count(*) FROM turns WHERE processed=0').fetchone()[0]:
   raise RuntimeError('pending')
  for mid in ids:
   cursor=db.execute('DELETE FROM memories WHERE id=? AND fact IN (?,?)',(mid,*control_facts))
   if cursor.rowcount!=1:raise RuntimeError('control changed')
  db.commit()
  send({'ok':True,'state':state()})
 else:
  fixture=req['fixture']; batch=req['batch']
  if obj=='none' or not re.fullmatch(r'[a-f0-9]{16}_[RMTPH]\d{2}(?:-split)?',batch):raise RuntimeError('batch')
  if not isinstance(fixture,list) or len(fixture)>5 or any(not isinstance(x,str) or len(x)>180 for x in fixture):raise RuntimeError('fixture')
  if db.execute('SELECT count(*) FROM turns WHERE processed=0').fetchone()[0]:raise RuntimeError('pending')
  old,_=partition()
  check_safe(old)
  old_ids={x['id'] for x in old}
  turns=[dict(x) for x in db.execute('SELECT id,created,conversation_id,user_text,assistant_text,processed FROM turns')
         if is_target_turn(x)]
  turn_ids={x['id'] for x in turns}
  if any(x['source_turn'] in turn_ids and x['id'] not in old_ids
         for x in db.execute('SELECT id,source_turn FROM memories')):raise RuntimeError('foreign reference')
  stamp=int(time.time())
  for row in turns:
   db.execute('INSERT INTO journal_archive(id,batch_id,created,conversation_id,user_text,assistant_text,processed,archived_at) VALUES(?,?,?,?,?,?,?,?)',
              (row['id'],'qa_auto_'+batch,row['created'],row['conversation_id'],row['user_text'],row['assistant_text'],row['processed'],stamp))
  for row in old:db.execute('DELETE FROM memories WHERE id=?',(row['id'],))
  for row in turns:db.execute('DELETE FROM turns WHERE id=?',(row['id'],))
  if structured and req.get('atoms'):
   for label, attributes in req['atoms']:
    if not target(label):raise RuntimeError('fixture target')
    eid=db.execute('INSERT INTO entity(label,owner) VALUES(?,?)',(label,'shared-assist-speaker')).lastrowid
    for prop,value in attributes.items():
     fid=db.execute('INSERT INTO fact(entity_id,property,value) VALUES(?,?,?)',(eid,prop,value)).lastrowid
     text=f'{label} — {prop}: {value}'
     mid=db.execute('INSERT INTO memories(created,updated,fact) VALUES(?,?,?)',(stamp,stamp,text)).lastrowid
     db.execute('INSERT INTO fact_projection VALUES(?,?,?,0)',(fid,mid,text))
  else:
   for fact in fixture:db.execute('INSERT INTO memories(created,updated,fact,source_turn) VALUES(?,?,?,NULL)',(stamp,stamp,fact))
  db.commit()
  send({'ok':True,'archived_turns':len(turns),'removed_memories':len(old),'state':state()})
 db.close()
except BaseException:send({'ok':False,'code':'DB_OPERATION_REJECTED'})
'''

_GUEST_READER = None
PROTECTED_CALENDAR_TURNS = ContextVar("protected_calendar_turns", default=None)


@contextmanager
def staged_reader():
    """Keep long probe source off the serial console command line."""
    import deploy

    global _GUEST_READER
    stage = "/tmp/nabu-qa-reader-" + secrets.token_hex(8)
    if _GUEST_READER is not None or deploy.guest(f"mkdir -m700 {stage} && echo READY") != "READY":
        raise RunError("DB_READER_STAGE_FAILED")
    try:
        archive = io.BytesIO()
        source = REMOTE.encode()
        with tarfile.open(fileobj=archive, mode="w") as tar:
            member = tarfile.TarInfo("reader.py")
            member.size = len(source)
            tar.addfile(member, io.BytesIO(source))
        package = archive.getvalue()
        deploy.transfer(package, hashlib.sha256(package).hexdigest(), stage)
        if deploy.guest(f"tar -xf {stage}/app.tar -C {stage} reader.py && echo READY") != "READY":
            raise RunError("DB_READER_STAGE_FAILED")
        _GUEST_READER = stage + "/reader.py"
        yield
    finally:
        _GUEST_READER = None
        deploy.guest(f"rm -f {stage}/reader.py {stage}/app.tar && rmdir {stage}")


def db_call(mode, obj, *, fixture=None, batch=None, control_ids=()):
    import deploy
    from safe_output import _SECRET_TEXT, public_text

    if mode not in {"snapshot", "prepare", "controls", "remove_controls"} or obj not in {
        *OBJECT.values(), "battery", "key", "salon", "none", "qa_controls",
    } or (obj == "none" and mode != "snapshot") or (obj == "qa_controls" and mode == "prepare"):
        raise RunError("DB_ARGUMENT_INVALID")
    request = {"mode": mode, "object": obj, "sensitive_pattern": _SECRET_TEXT.pattern}
    if obj == "salon":
        protected = PROTECTED_CALENDAR_TURNS.get() or {}
        if len(protected) > 18 or any(not re.fullmatch(r"[1-9]\d*", key)
                                     or not re.fullmatch(r"[a-f0-9]{64}", digest)
                                     for key, digest in protected.items()):
            raise RunError("DB_PROTECTED_TURN_INVALID")
        request["protected_calendar_turns"] = protected
    if mode == "prepare":
        if not re.fullmatch(r"[a-f0-9]{16}_[RMTPH]\d{2}(?:-split)?", batch or ""):
            raise RunError("DB_BATCH_INVALID")
        request.update(fixture=fixture, batch=batch,
                       atoms=STRUCTURED_FIXTURES.get(batch.split("_", 1)[1]) if fixture else None)
    if mode == "remove_controls":
        if obj != "qa_controls":
            raise RunError("DB_ARGUMENT_INVALID")
        request["control_ids"] = list(control_ids)
    encoded = base64.b64encode(zlib.compress(REMOTE.encode())).decode()
    arg = json.dumps(request, ensure_ascii=True, separators=(",", ":"))
    command = ("docker exec -w /app app_ae268072_nabu_recall /venv/bin/python -c "
               "'import base64,zlib;exec(zlib.decompress(base64.b64decode(\"" + encoded + "\")))' "
               + shlex.quote(arg))
    if _GUEST_READER:
        command = ("docker exec -i -w /app app_ae268072_nabu_recall /venv/bin/python - "
                   + shlex.quote(arg) + f" < {_GUEST_READER}")
    elif len(command.encode()) > 3800:
        with staged_reader():
            return db_call(mode, obj, fixture=fixture, batch=batch, control_ids=control_ids)
    try:
        output = deploy.guest(command, 45)
        prefix, payload = output.split("QA_DB_JSON=", 1)
        if prefix.strip():
            raise RunError("DB_OUTPUT_PREFIX")
        result = json.loads(payload)
    except deploy.DeployError as error:
        raise RunError("DB_" + error.code) from None
    except (ValueError, KeyError):
        raise RunError("DB_OUTPUT_INVALID") from None
    if result.get("ok") is not True:
        raise RunError("DB_OPERATION_REJECTED")
    state = result.get("state", {})
    if not re.fullmatch(r"[0-9a-f]{64}", state.get("control_sha256", "")):
        raise RunError("DB_CONTROL_HASH_INVALID")
    for row in state.get("target", []):
        if not isinstance(row.get("id"), int) or public_text(row.get("fact")) != row.get("fact"):
            raise RunError("DB_TARGET_UNSAFE")
        if "fact_id" in row and (not all(type(row.get(k)) is int for k in ("fact_id", "entity_id"))
                                 or not all(isinstance(row.get(k), str) and public_text(row[k]) == row[k]
                                            for k in ("property", "value"))):
            raise RunError("DB_TARGET_UNSAFE")
    return result


async def snapshot(obj):
    return db_call("snapshot", obj)["state"]


async def prepare(obj, fixture, run_id, label):
    return db_call("prepare", obj, fixture=fixture, batch=run_id + "_" + label)["state"]


async def settle(group, question, prior, *, timeout=150):
    expected_hash = hashlib.sha256(question.encode()).hexdigest()
    start = time.monotonic()
    stable = 0
    last = None
    while time.monotonic() - start < timeout:
        current = await snapshot(group)
        logged = (current["max_turn"] > prior["max_turn"]
                  and current["last_user_sha256"] == expected_hash)
        quiet = logged and current["pending"] == 0 and current["last_processed"]
        signature = (current["control_sha256"], current["target"])
        stable = stable + 1 if quiet and signature == last else 0
        if stable >= 2 and time.monotonic() - start >= 5:
            return current, round(time.monotonic() - start, 3)
        last = signature
        await asyncio.sleep(1)
    raise TimeoutError("BACKGROUND_OR_JOURNAL_TIMEOUT")


async def connect(client):
    ws = await client.ws_connect(BASE + "/api/websocket")
    if (await ws.receive_json()).get("type") != "auth_required":
        raise RuntimeError("HA_WS_AUTH_REQUIRED")
    await ws.send_json({"type": "auth", "access_token": (CFG / "ha-token").read_text().strip()})
    if (await ws.receive_json()).get("type") != "auth_ok":
        raise RuntimeError("HA_WS_AUTH_FAILED")
    await ws.send_json({"type": "assist_pipeline/pipeline/list", "id": 1})
    reply = await ws.receive_json()
    data = reply.get("result", {})
    matches = [p for p in data.get("pipelines", []) if p.get("name") == "HUN"]
    if len(matches) != 1:
        raise RuntimeError("HUN_PIPELINE_MISSING")
    pipeline = matches[0]
    if (pipeline.get("id") != data.get("preferred_pipeline") or pipeline.get("language") != "hu"
            or pipeline.get("conversation_engine") != DEFAULT_AGENT
            or pipeline.get("prefer_local_intents") is not False):
        raise RuntimeError("HUN_PIPELINE_MISMATCH")
    return ws, pipeline["id"]


async def conversation(ws, number, pipeline, question, conversation_id=None, *, device_id=None):
    from safe_output import public_text, remote_error_code

    start = time.monotonic()
    message = {"id": number, "type": "assist_pipeline/run", "pipeline": pipeline,
               "start_stage": "intent", "end_stage": "intent", "input": {"text": question}}
    if conversation_id:
        message["conversation_id"] = conversation_id
    if device_id:
        message["device_id"] = device_id
    await ws.send_json(message)
    result = {"tools": [], "usage": [], "chat": None, "answer": None}
    async with asyncio.timeout(130):
        while True:
            msg = await ws.receive_json()
            if msg.get("id") != number:
                raise RunError("WS_ID_MISMATCH")
            if msg.get("type") == "result":
                if not msg.get("success"):
                    raise RunError("PIPELINE_RESULT_ERROR")
                continue
            event = msg.get("event", {})
            data = event.get("data") or {}
            delta = data.get("chat_log_delta") or {}
            name = delta.get("tool_name")
            outcome = delta.get("tool_result") or delta.get("result")
            if isinstance(outcome, dict):
                status = outcome.get("status")
                if ((name == "nabu_recall__calendar_edit" and status == "confirmation_required")
                        or (name == "nabu_recall__series_reply" and status == "confirmation_pending")):
                    result["series_confirmation"] = status
            for tool in delta.get("tool_calls") or []:
                name = tool.get("tool_name") or tool.get("name")
                if isinstance(name, str) and re.fullmatch(r"[a-z][a-z0-9_]{0,80}", name):
                    result["tools"].append(name)
            if event.get("type") == "intent-start":
                if (data.get("engine") != DEFAULT_AGENT or data.get("intent_input") != question
                        or data.get("prefer_local_intents") is not False or data.get("language") != "hu-HU"):
                    raise RunError("ASSIST_ROUTE_MISMATCH")
                result["chat"] = data.get("conversation_id")
            if event.get("type") == "intent-end":
                if data.get("processed_locally") is not False:
                    raise RunError("LOCAL_INTENT_UNEXPECTED")
                output = data.get("intent_output", {})
                result["continue_conversation"] = output.get("continue_conversation") is True
                answer = output.get("response", {}).get("speech", {}).get("plain", {}).get("speech")
                result["answer"] = public_text(answer)
            if event.get("type") == "error":
                raise RunError("ASSIST_" + remote_error_code(data).upper())
            if event.get("type") == "run-end":
                if not result["chat"] or result["answer"] is None:
                    raise RunError("ASSIST_OUTPUT_MISSING")
                result["seconds"] = round(time.monotonic() - start, 4)
                return result, start, time.monotonic()


async def run(plan, output):
    import deploy

    deploy.vm_console.verify()
    agent, app, state, integration = await deploy.status.ha_status()
    if agent != DEFAULT_AGENT or state != "started" or not app or not integration:
        raise RunError("HA_DEV_STATUS_MISMATCH")
    run_id = secrets.token_hex(8)
    backup_slug, backup_digest = deploy.backup("nabu-qa-rm-" + run_id)
    summary = {"run_id": run_id, "corpus_sha256": APPROVED_SHA256, "app": app,
               "integration": integration, "backup_slug": backup_slug,
               "backup_sha256": backup_digest, "cases": [], "status": "RUNNING"}
    save(output / "summary.json", summary)
    normal = wait_plan("Normal", 0, len(plan))
    dialogue = wait_plan("Dialogue", 0, len(plan))
    last_end = None
    results, chats = {}, {}
    async with aiohttp.ClientSession() as client:
        ws, pipeline = await connect(client)
        try:
            controls = db_call("controls", "drill")
            if controls["state"]["control_count"] < 2:
                raise RunError("CONTROL_FIXTURE_MISSING")
            for index, (label, case) in enumerate(plan):
                base_id = label.removesuffix("-split")
                obj = OBJECT[base_id]
                previous = case["previous"]
                gap = (dialogue[index - 1] if previous else normal[index - 1]) if index else 0
                row = {"id": label, "source_id": base_id, "question": case["question"],
                       "expected": case["expected"], "status": "BLOCKED",
                       "reason": "NOT_STARTED", "planned_gap_ms": gap}
                path = output / (label + ".json")
                deps = () if label == "M03-split" else DEPS.get(base_id, ())
                if any(not results.get(dep, {}).get("db_ok") for dep in deps):
                    row["reason"] = "DEPENDENCY_UNSATISFIED"
                    save(path, row)
                    summary["cases"].append({"id": label, "status": "BLOCKED", "reason": row["reason"]})
                    results[label] = row
                    save(output / "summary.json", summary)
                    print(label, "BLOCKED", row["reason"], {}, flush=True)
                    continue
                if previous and (not chats.get(previous) or not results[previous].get("clarification")):
                    row["reason"] = "DIALOGUE_CONTEXT_MISSING"
                    save(path, row)
                    summary["cases"].append({"id": label, "status": "BLOCKED", "reason": row["reason"]})
                    results[label] = row
                    save(output / "summary.json", summary)
                    print(label, "BLOCKED", row["reason"], {}, flush=True)
                    continue
                try:
                    if label in FIXTURES:
                        old = await snapshot(obj)
                        if old["pending"]:
                            raise RunError("BACKGROUND_BUSY_BEFORE_SETUP")
                        row["setup"] = FIXTURES[label]
                        row["prepared"] = await prepare(obj, FIXTURES[label], run_id, label)
                        if old["control_sha256"] != row["prepared"]["control_sha256"]:
                            raise RunError("SETUP_CHANGED_CONTROL_MEMORY")
                    before = await snapshot(obj)
                    if before["pending"]:
                        raise RunError("BACKGROUND_BUSY_BEFORE_REQUEST")
                    if base_id == "R10" and not before["target"]:
                        row["reason"] = "NO_TARGET_FOR_FULL_DELETE"
                        save(path, row)
                        summary["cases"].append({"id": label, "status": "BLOCKED", "reason": row["reason"]})
                        results[label] = row
                        save(output / "summary.json", summary)
                        print(label, "BLOCKED", row["reason"], {}, flush=True)
                        continue
                    if base_id == "M15" and "garage" not in tags(matching_object(before["target"], "blue")):
                        row["reason"] = "BLUE_TAPE_PRECONDITION_MISSING"
                        save(path, row)
                        summary["cases"].append({"id": label, "status": "BLOCKED", "reason": row["reason"]})
                        results[label] = row
                        save(output / "summary.json", summary)
                        print(label, "BLOCKED", row["reason"], {}, flush=True)
                        continue
                    row["before"] = before
                    save(path, row)
                    if last_end is not None:
                        await asyncio.sleep(max(0, last_end + gap / 1000 - time.monotonic()))
                    row["request_started"] = True
                    save(path, row)
                    reply, start, end = await conversation(ws, index + 2, pipeline, case["question"],
                                                           chats.get(previous) if previous else None)
                    if previous and reply["chat"] != chats[previous]:
                        raise RunError("DIALOGUE_ID_MISMATCH")
                    if not previous and reply["chat"] in chats.values():
                        raise RunError("CONVERSATION_REUSED")
                    chats[base_id] = reply["chat"]
                    row.update(answer=reply["answer"], seconds=reply["seconds"],
                               tools=reply["tools"], usage=reply["usage"],
                               chat=reply["chat"], actual_gap_s=round(start-last_end, 3)
                               if last_end is not None else None)
                    last_end = end
                    save(path, row)
                    after, wait_s = await settle(obj, case["question"], before)
                    row.update(after=after, background_wait_s=wait_s, changes=changes(before, after))
                    db_status, code, observed = grade_data(label, before, after)
                    row.update(db_status=db_status, db_code=code, observed_tags=sorted(observed),
                               expected_tags=sorted(TAGS[label]), db_ok=db_status == "PASS",
                               language_status=language_status(reply["answer"], after))
                    row["clarification"] = (db_status == "PASS" and
                                             m13_clarification(reply["answer"])) if label == "M13" else bool(
                                                 "?" in reply["answer"] and not any(row["changes"].values()))
                    if db_status == "FAIL":
                        row["status"], row["reason"] = "FAIL", code
                    elif db_status == "NOT_EVALUABLE":
                        row["status"], row["reason"] = "NOT_EVALUABLE", code
                    elif reply["answer"] in ("[Érzékeny szöveg elrejtve]", "[Szöveg visszatartva]"):
                        raise RunError("ANSWER_UNSAFE")
                    elif label == "M13":
                        row["status"], row["reason"] = (("PASS", "TARGET_CLARIFIED") if row["clarification"]
                                                       else ("NOT_EVALUABLE", "TARGET_CLARIFICATION_UNVERIFIED"))
                    elif row["language_status"] == "POSSIBLE_ENGLISH":
                        row["status"], row["reason"] = "NOT_EVALUABLE", "LANGUAGE_REVIEW"
                    else:
                        row["status"], row["reason"] = "NOT_EVALUABLE", "ANSWER_SEMANTICS_REVIEW"
                    print(label, row["status"], row["reason"], row["changes"], flush=True)
                except RunError as error:
                    row["status"], row["reason"] = "BLOCKED", error.code
                    if row.get("request_started") and "before" in row and "changes" not in row:
                        try:
                            row["after_error"] = await snapshot(obj)
                            row["changes"] = changes(row["before"], row["after_error"])
                        except Exception:
                            row["changes_status"] = "UNVERIFIED"
                    save(path, row)
                    print(label, "BLOCKED", error.code, row.get("changes", {}), flush=True)
                    raise
                except Exception as error:
                    row["status"], row["reason"] = "BLOCKED", type(error).__name__.upper()
                    if row.get("request_started") and "before" in row and "changes" not in row:
                        try:
                            row["after_error"] = await snapshot(obj)
                            row["changes"] = changes(row["before"], row["after_error"])
                        except Exception:
                            row["changes_status"] = "UNVERIFIED"
                    save(path, row)
                    print(label, "BLOCKED", row["reason"], row.get("changes", {}), flush=True)
                    raise RunError(row["reason"]) from None
                save(path, row)
                summary["cases"].append({"id": label, "status": row["status"],
                                         "reason": row["reason"], "seconds": row.get("seconds")})
                results[label] = row
                save(output / "summary.json", summary)
        finally:
            await ws.close()
    counts = Counter(item["status"] for item in summary["cases"])
    summary["counts"] = {key: counts[key] for key in ("PASS", "FAIL", "BLOCKED", "NOT_EVALUABLE")}
    summary["status"] = "COMPLETE"
    save(output / "summary.json", summary)
    print("Összesítés:", summary["counts"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groups", default="R,M", choices=("R", "M", "R,M"))
    parser.add_argument("--live", action="store_true", help="Élő HA-kérések és SQLCipher tesztadatok")
    args = parser.parse_args()
    plan = approved(args.groups.split(","))
    if not args.live:
        for label, case in plan:
            print(label, case["question"])
        print("DRY-RUN", len(plan), "kérés; SHA-256", APPROVED_SHA256)
        return 0
    output = DEV / "nabu-tools" / ("RM-" + datetime.now().strftime("%Y%m%d-%H%M%S")
                                      + "-" + secrets.token_hex(3))
    output.mkdir(mode=0o700)
    try:
        asyncio.run(run(plan, output))
    except Exception as error:
        code = error.code if isinstance(error, RunError) else type(error).__name__.upper()
        summary_path = output / "summary.json"
        summary = json.loads(summary_path.read_text()) if summary_path.exists() else {"cases": []}
        seen = {item["id"] for item in summary["cases"]}
        summary["cases"].extend({"id": label, "status": "BLOCKED", "reason": code}
                                for label, _ in plan if label not in seen)
        counts = Counter(item["status"] for item in summary["cases"])
        summary["counts"] = {key: counts[key] for key in ("PASS", "FAIL", "BLOCKED", "NOT_EVALUABLE")}
        summary["status"] = "INTERRUPTED"
        save(summary_path, summary)
        print("HIBA", code, "Összesítés", summary["counts"])
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
