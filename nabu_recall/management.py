"""Lightweight Hungarian memory-command routing. No new memory layers."""
import re
import unicodedata

DELETE = re.compile(r"\b(?:töröld|törölj|felejtsd|felejts|távolítsd|távolíts)\b", re.I)
EDIT = re.compile(r"\b(?:javítsd|javítsuk|javíts|javítsam|módosítsd|módosítsuk|módosíts|változtasd|írd\s+át|helyesbítsd|helyesbíts|ki\s+kell\s+javítani|ezt\s+is\s+javítsuk)\b", re.I)
SAVE = re.compile(r"\b(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|mentsd\s+el|mentsük\s+el|tárold\s+el|rögzítsd)\b", re.I)
BULK = re.compile(r"\b(?:mindent|mindet|minden|összes(?:et|t)?|valamennyit|teljes(?:en)?|reset|full\s*clean|ürítsd|minden\s+emlék)\b", re.I)

_DASHBOARD_DELETE = re.compile(
    r"\s*(?:kérlek,?\s+)?(?:töröld|felejtsd\s+el|távolítsd\s+el)\s+"
    r"a[z]?\s+#([1-9][0-9]{0,18})(?:-(?:as|es|os|ös))?\s+"
    r"(?:tartós\s+)?emlék(?:et|edet|emet)[.!]?\s*", re.I)


def dashboard_delete_id(text):
    """Recognize only a complete explicit request to delete one dashboard row."""
    match = _DASHBOARD_DELETE.fullmatch(text) if isinstance(text, str) else None
    if match:
        memory_id = int(match[1])
        if memory_id <= 2**63 - 1:
            return memory_id


# Requests targeting the Home Assistant calendar are actions, not durable-memory commands.
CALENDAR_DESTINATION = re.compile(
    r"\b(?:naptárba|naptárban|naptárból|naptáramba|naptáramban|"
    r"naptáradba|naptáradban|naptáresemény\w*|naptárbejegyzés\w*)\b", re.I)

def calendar_action(text):
    if not isinstance(text, str):
        return False
    if re.search(r"\b(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|(?:mentsd|mentsük|tárold)\s+el,?\s+hogy)\b", text, re.I):
        return False
    # Explicit memory destination or a memory object at the end of the
    # command is distinct from a calendar event whose title contains "memória".
    if re.search(r"\b(?:memóriából|memóriában|memóriába|emlékeimből|emlékeinkből)\b", text, re.I):
        return False
    if re.search(r"\b(?:emléket|emlékeket|emlékemet|emlékeimet|emlékeinket)\s*[.!? ]*$", text, re.I):
        return False
    if CALENDAR_DESTINATION.search(text):
        return True
    # Explicit event objects belong to the calendar, even without the word 'naptár'.
    if re.search(r"\b(?:eseményt|eseményeket|eseménysorozatot|eseménysorozatokat|eseménysorozatát|eseménysorozatait|alkalmat|alkalmát|alkalmait|alkalmakat)\b", text, re.I):
        if re.search(r"\b(?:töröld|törölj|távolítsd|módosítsd|javítsd|változtasd|írd\s+át|nevezd\s+át|tedd\s+át|helyezd\s+át)\b", text, re.I):
            return True
    return bool(re.search(r"\b(?:esemény\w*|alkalom\w*|eseménysorozat\w*)\b", text, re.I)
                and re.search(r"\b(?:január|február|március|április|május|június|július|augusztus|szeptember|október|november|december|ma|mai|holnap|holnapi|holnapután|holnaputáni|tegnap|tegnapi|következő|sorozat\w*)\b", text, re.I))


def calendar_mutation_command(text):
    """A calendar write must not become a durable memory write on replay."""
    return calendar_action(text) and bool(DELETE.search(text) or EDIT.search(text))


def operation_kind(text):
    if not isinstance(text, str) or len(text) > 2000:
        return None
    if calendar_action(text):
        return None
    if DELETE.search(text) or EDIT.search(text):
        # A quantified request with an explicit object still needs a scoped
        # interpretation. Bare resets and memory-wide quantifiers stay blocked.
        if BULK.search(text):
            residual = BULK.sub("", DELETE.sub("", text))
            if (not DELETE.search(text) or
                    not any(len(w) >= 3 and not w.startswith(("emlék", "memóri"))
                            for w in re.findall(r"\w+", residual.casefold()))):
                return "blocked"
        return "delete" if DELETE.search(text) else "update"
    if SAVE.search(text):
        return "add"
    return None

def validate_change(kind, operations, memories):
    if kind not in ("delete", "update", "add") or not isinstance(operations, list) or len(operations) != 1:
        return None
    op = operations[0]
    allowed = ("add", "update") if kind == "add" else (kind,)
    if not isinstance(op, dict) or op.get("action") not in allowed:
        return None
    action = op["action"]
    if action in ("update", "delete"):
        if type(op.get("id")) is not int or op["id"] not in {m["id"] for m in memories}:
            return None
    if action in ("update", "add"):
        if not isinstance(op.get("fact"), str) or not op["fact"].strip() or len(op["fact"]) > 1500:
            return None
    return op

def validate_batch(kind, operations, memories):
    """Bounded non-destructive batch; every target validated before writing."""
    if not isinstance(operations, list) or not 1 <= len(operations) <= 8:
        return None
    if kind == "delete":  # requires a reviewed scope.Plan
        return None
    checked = [validate_change(kind, [op], memories) for op in operations]
    if any(op is None for op in checked):
        return None
    ids = [op["id"] for op in checked if op["action"] in ("update", "delete")]
    if len(ids) != len(set(ids)):
        return None
    facts = [op["fact"].strip() for op in checked if op["action"] != "delete"]
    if len(facts) != len(set(facts)):
        return None
    return [{key: value for key, value in op.items() if key in ("id", "action", "fact")}
            for op in checked]


def context_needed(text):
    """Only elliptical imperative requests may consult the preceding conversation turn."""
    if not isinstance(text, str):
        return False
    compact = re.sub(r"[.!?\s]+", " ", text).strip().casefold()
    return compact in ("mentsd el", "mentsük el", "jegyezd meg", "tárold el",
                       "ezt mentsd el", "azt mentsd el", "ezt jegyezd meg", "jegyezd meg ezt", "jegyezd meg azt", "tárold el ezt")

def previous_context(turns, conversation_id, now, max_age=300):
    """Never infer an antecedent across conversations, missing IDs or old turns."""
    if not conversation_id or not isinstance(conversation_id, str):
        return None
    for item in turns:
        if item.get("conversation_id") != conversation_id:
            continue
        created = item.get("created")
        if type(created) is not int or not (0 <= now - created <= max_age):
            return None
        candidate = item.get("user_text", "")
        if not isinstance(candidate, str) or not candidate.strip():
            return None
        if operation_kind(candidate) in ("delete", "blocked"):
            return None
        if context_needed(candidate):
            return None
        return candidate[:2000]
    return None



def identical_existing_fact(candidate, memories):
    """Idempotent save acknowledgement only for a literal matching fact.

    Never claim a fuzzy/semantic match without verification. No database write.
    """
    if not isinstance(candidate, str):
        return False
    def normalize(value):
        value = unicodedata.normalize("NFKC", value).casefold()
        return re.sub(r"[.!?,;:\s]+", " ", value).strip()
    target = normalize(candidate)
    return bool(target) and any(
        isinstance(item.get("fact"), str) and
        normalize(item["fact"]) == target for item in memories
    )
