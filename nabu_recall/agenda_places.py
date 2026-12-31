"""Read-only projection of current durable addresses for Agenda."""
import re
import unicodedata

_ADDRESS_PROPERTIES = {"cim", "pontos cim", "utcacim", "address", "helyszin", "helyszin cime"}
_PERSON_PROPERTIES = {"munkahely cime": "Munkahely", "iroda cime": "Munkahely",
                      "workplace address": "Munkahely", "work address": "Munkahely",
                      "szokasos helyszin cime": "Szokásos helyszín"}
_WORK_NAMES = {"iroda", "munka", "munkahely", "munkahelye", "munkahelyre", "munkahelyere"}
_WORK_PROPERTIES = {"workplace", "employer", "munkahely", "munkahelye", "munkaltato"}
_USUAL_NAMES = {"szokasos cim", "szokasos helyszin"}
_PLACE_HEAD = re.compile(r"(.+?)\s+(?:címe|utcacíme)\s*[:=]\s*(.+)", re.IGNORECASE)
_PERSON_HEAD = re.compile(r"(.+?)\s+(munkahelyének|irodájának|szokásos helyszínének)", re.IGNORECASE)
_POSTAL_ADDRESS = re.compile(
    r"(?:\d{4}\s+)?[^\W\d_]+(?:[ -][^\W\d_]+)*,\s*"
    r"[\w .–-]+\s(?:utca|u\.?|út|útja|tér|körút|köz|sétány|sor|rakpart|fasor|dűlő)"
    r"\s*\d+[\w/.-]*(?:,\s*\d{4})?", re.IGNORECASE)


def exact_name(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def folded(value):
    return "".join(c for c in unicodedata.normalize("NFKD", exact_name(value))
                   if not unicodedata.combining(c))


def place_key(value):
    name = folded(value)
    if name in _WORK_NAMES:
        return "munkahely"
    if name in _USUAL_NAMES:
        return "szokasos helyszin"
    return exact_name(value)


def lookup_address(db, label, people):
    key = place_key(label)
    matched = set(map(exact_name, people))
    generic = key in {"munkahely", "szokasos helyszin"}
    rows = db.execute(
        "SELECT e.id,e.label,e.owner,f.property,f.value FROM fact f JOIN entity e ON e.id=f.entity_id").fetchall()
    workplaces = set()
    workplace_names = set()
    if key == "munkahely":
        for eid, name, owner, prop, value in rows:
            owner = exact_name(owner or "") if owner != "shared-assist-speaker" else ""
            prop = folded(prop).replace("_", " ")
            if prop == "workplace of" and exact_name(value) in matched and (not owner or owner in matched):
                workplaces.add(eid)
            elif prop in _WORK_PROPERTIES and (owner or exact_name(name)) in matched:
                # The converse representation links a person to the place by name.
                if not _POSTAL_ADDRESS.fullmatch(value.strip()):
                    workplace_names.add(exact_name(value))
    addresses = set()
    for eid, name, owner, prop, value in rows:
        linked_workplace = False
        if owner == "shared-assist-speaker":
            owner = None
        if prop == "legacy_text":
            legacy = _PLACE_HEAD.fullmatch(value.strip())
            if not legacy:
                continue
            name, value = legacy.groups()
            name = re.sub(r"^az?\s+", "", name, flags=re.IGNORECASE)
            personal = _PERSON_HEAD.fullmatch(name)
            if personal:
                owner, role = personal.groups()
                name = "Szokásos helyszín" if role.casefold().startswith("szokásos") else "Munkahely"
        else:
            property_name = folded(prop).replace("_", " ")
            if property_name in _PERSON_PROPERTIES:
                owner, name = owner or name, _PERSON_PROPERTIES[property_name]
            elif key == "munkahely" and property_name in _WORK_PROPERTIES:
                owner, name = owner or name, "Munkahely"
            elif property_name not in _ADDRESS_PROPERTIES:
                continue
            elif key == "munkahely" and (eid in workplaces or exact_name(name) in workplace_names):
                linked_workplace = True
        if (owner and exact_name(owner) not in matched) or (
                not linked_workplace and (not name or place_key(name) != key or (generic and not owner))):
            continue
        address = value.strip()
        if len(address) <= 200 and address.isprintable() and _POSTAL_ADDRESS.fullmatch(address):
            addresses.add(address.rstrip("."))
    if len(addresses) == 1:
        return {"status": "ok", "address": addresses.pop()}
    return {"status": "ambiguous" if addresses else "not_found"}
