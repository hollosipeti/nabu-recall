"""Lightweight Hungarian memory-command routing. No new memory layers."""
import re
import unicodedata

DELETE = re.compile(r"\b(?:töröld|törölj|felejtsd|felejts|távolítsd|távolíts)\b", re.I)
EDIT = re.compile(r"\b(?:javítsd|javítsuk|javíts|javítsam|módosítsd|módosítsuk|módosíts|változtasd|írd\s+át|helyesbítsd|helyesbíts|ki\s+kell\s+javítani|ezt\s+is\s+javítsuk)\b", re.I)
SAVE = re.compile(r"\b(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|mentsd\s+el|mentsük\s+el|tárold\s+el|rögzítsd)\b", re.I)
BULK = re.compile(r"\b(?:mindent|mindet|minden|összes(?:et|t)?|valamennyit|teljes(?:en)?|reset|full\s*clean|ürítsd|minden\s+emlék)\b", re.I)

# Requests targeting the Home Assistant calendar are actions, not durable-memory commands.
CALENDAR_DESTINATION = re.compile(
    r"\b(?:naptárba|naptárban|naptárból|naptáramba|naptáramban|"
    r"naptáradba|naptáradban|naptáresemény\w*|naptárbejegyzés\w*)\b", re.I)

def calendar_action(text):
    """Recognize the explicit destination/object, not commands inside titles."""
    if not isinstance(text, str):
        return False
    # Quoted event titles and reported commands do not change the destination.
    text = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text)
    if re.match(r"^\s*(?:(?:kérlek|légy szíves|légyszi|de|akkor|most)\s*[, ]+)*"
                r"(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|(?:mentsd|mentsük|tárold|rögzítsd)\s*(?:el)?[,]?\s+hogy)\b",
                text, re.I):
        return False
    if re.search(r"\b(?:memóriából|memóriában|memóriába|emlékeimből|emlékeinkből)\b", text, re.I):
        return False
    if re.search(r"\b(?:emléket|emlékeket|emlékemet|emlékeimet|emlékeinket)\s*[.!? ]*$", text, re.I):
        return False
    if CALENDAR_DESTINATION.search(text):
        return True
    if re.search(r"\b(?:eseményt|eseményeket|eseményét|eseményeit|eseménysorozatot|eseménysorozatokat|eseménysorozatát|eseménysorozatait)\b", text, re.I):
        if re.search(r"\b(?:töröld|törölj|távolítsd|módosítsd|javítsd|változtasd|írd\s+át|nevezd\s+át|tedd\s+át|helyezd\s+át|hozz\s+létre|vegyél\s+fel|rögzítsd)\b", text, re.I):
            return True
    return bool(re.search(r"\b(?:esemény\w*|alkalom\w*|eseménysorozat\w*)\b", text, re.I)
                and re.search(r"\b(?:január|február|március|április|május|június|július|augusztus|szeptember|október|november|december|ma|mai|holnap|holnapi|holnapután|holnaputáni|tegnap|tegnapi|következő|sorozat\w*)\b", text, re.I))


def memory_command_kind(text):
    """Classify a direct memory command, not a quoted or embedded imperative.

    Calendar destination is checked separately by the caller. Keep the existing
    explicit and contextual memory commands; never infer a mutation from a
    question, a negation or words in the content of another request.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        return None
    masked = re.sub(r'"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»', " ", text)
    plain = " ".join(masked.casefold().split())
    prefix = r"^\s*(?:(?:kérlek|légy szíves|légyszi|de|akkor|most|ezt(?: is)?|azt(?: is)?)\s*[, ]+)*"
    delete = r"(?:töröld|törölj|felejtsd|felejts|távolítsd|távolíts)"
    edit = r"(?:javítsd|javítsuk|javíts|javítsam|módosítsd|módosítsuk|módosíts|változtasd|írd\s+át|helyesbítsd|helyesbíts|ki\s+kell\s+javítani)"
    save = r"(?:jegyezd\s+meg|emlékezz\s+(?:rá|arra)|mentsd\s+el|mentsük\s+el|tárold\s+el|rögzítsd)"
    if re.match(prefix + save + r"\b", plain):
        # The main speech act is a save even if its payload contains "töröld".
        return "add"
    if re.match(prefix + r"(?:ne|nem|mit|miért|mikor|hogyan|hogy|emlékszel|tudod|elmondanád)\b", plain):
        return None
    explicit_memory = bool(re.search(
        r"\b(?:memóriából|memóriában|memóriába|emlékeimből|emlékeinkből|emléket|emlékeket|emlékemet|emlékeimet|emlékeinket)\b", plain))
    # A target that is explicitly a native timer, device setting or reminder
    # does not become memory management simply because the verb is shared.
    if not explicit_memory and re.search(
            r"\b(?:időzítő\w*|timer\w*|visszaszámlál\w*|emlékeztető(?:t|ket|met|imet|inket|det|jét|jüket)?|fényer(?:ő|ej)\w*|hanger(?:ő|ej)\w*|célhőmérséklet\w*|színhőmérséklet\w*)\b", plain):
        return None
    # A direct adjustment of a device's operating property belongs to
    # native HA. An explicit memory object always takes precedence.
    if not explicit_memory and re.match(prefix + r"(?:módosítsd|módosíts|változtasd|állítsd|állíts)\b", plain):
        if re.search(r"\b(?:lámpa\w*|világítás\w*|termosztát\w*|fűtés\w*|klíma\w*|redőny\w*|roló\w*)\b", plain) and re.search(
                r"\b(?:színét|színre|hőmérsékletét|üzemmódját|pozícióját|állását|beállított\s+hőmérséklet\w*)\b", plain):
            return None
    direct_delete = re.match(prefix + delete + r"\b", plain)
    direct_edit = re.match(prefix + edit + r"\b", plain)
    # Hungarian allows the explicit object before the imperative as well.
    if not direct_delete and not direct_edit and explicit_memory:
        front_object = re.match(r"^(?!(?:azt mondtam|azt kértem|a kérdés|a mondat)\b)[^.!?;]{1,120}?\s+(?P<verb>" + delete + "|" + edit + r")\b", plain)
        if front_object and not re.search(r"\b(?:hogy|azt mondta|azt kérte|ne|nem)\b", plain[:front_object.start("verb")]):
            direct_delete = re.fullmatch(delete, front_object["verb"])
            direct_edit = re.fullmatch(edit, front_object["verb"])
    # A concrete object's stored location can also precede a correction
    # imperative, without the word "emlék": "a mérőm helyét javítsd ki".
    # Limit this to an attributive object phrase, not reported speech or a
    # free-standing second request. Calendar/device boundaries still apply.
    if not direct_delete and not direct_edit and not explicit_memory:
        location_object = re.match(prefix + r"(?:a|az)\s+(?P<object>[\w-]+(?:\s+[\w-]+){0,4})\s+helyét\s+" + edit + r"\b", plain)
        if location_object and not re.search(
                r"\b(?:hogy|ne|nem|mondta|kérte|mondtam|kértem|azt|és|majd|aztán|találkozó\w*|megbeszélés\w*|esemény\w*|alkalom\w*|időpont\w*|naptár\w*)\b",
                location_object["object"]):
            direct_edit = True
    if direct_delete or direct_edit:
        # Keep the existing bulk-protection policy. Never use payload verbs to
        # choose a different mutation.
        if re.search(r"\b(?:mindent|mindet|minden|összes(?:et|t)?|valamennyit|teljes(?:en)?|reset|full\s*clean|ürítsd|minden\s+emlék)\b", plain):
            return "blocked"
        return "delete" if direct_delete else "update"
    # A fact followed by a separate explicit save request is still supported.
    if re.search(r"(?:[.!;]\s+)\s*" + save + r"\s*(?:ezt|azt)?[!. ]*$", plain):
        return "add"
    return None


def operation_kind(text):
    if calendar_action(text):
        return None
    return memory_command_kind(text)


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
    if kind == "delete" and len(operations) != 1:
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
    return checked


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
