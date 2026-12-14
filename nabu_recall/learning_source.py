"""Small source-of-truth guards for automatic memory learning.

The model is useful at extracting facts, but only USER assertions can justify
automatic memories. Assistant answers and absence-of-data statements cannot.
Explicit commands continue to use the separate synchronous management path.
"""
import re

_QUESTION = re.compile(
    r"^\s*(?:mi(?:t|kor|ért|lyen|k)?|ki|kik|hol|hogy(?:an)?|melyik|"
    r"mennyi|hány|van[- ]e|tudod|tudsz|emlékszel|"
    r"biztosan|más|és\s+mi)\b", re.I
)
_ABSENCE = re.compile(
    r"\b(?:nincs\s+megadva|nem\s+ismert|ismeretlen|"
    r"nincs\s+(?:erről\s+)?információ|nem\s+tudjuk)\b", re.I
)



# Narrow exclusions of plainly non-assertive speech. Do not reject negative
# factual assertions ("nem szeretem ...", "nem kék, hanem sárga") or habitual
# conditions ("ha olvasok, mindig ...").
_NON_ASSERTION = re.compile(
    r"^\s*(?:(?:kérlek|légy szíves|légyszi)\s*[, ]+)?"
    r"(?:ne|ugye|vajon|talán|lehet,?\s+hogy|azt\s+hiszem|nem\s+tudom|"
    r"nem\s+(?:azt\s+)?(?:kértem|mondtam|állítottam)|"
    r"tegyük\s+fel|tételezzük\s+fel|azt\s+mondtad|"
    r"(?:az\s+)?asszisztens\s+szerint)\b", re.I
)
_ACTION_HEAD = re.compile(
    r"^\s*(?:(?:kérlek|légy szíves|légyszi)\s*[, ]+)?"
    r"(?:kapcsold|oltsd|indíts|indítsd|állítsd|állíts|"
    r"emlékeztess|emlékeztesd|figyelmeztess|figyelmeztesd|"
    r"szólj|jelezd|jelezz|értesíts|értesítsd|"
    r"írd\s+be|hozz\s+létre|játssz|játszd|töröld|törölj|"
    r"mondd\s+(?:meg|el)|sorold\s+fel|mutasd\s+meg)\b", re.I
)
_SHORT_REPLY = re.compile(
    r"^\s*(?:igen|nem|rendben|oké|mehet|persze|köszönöm|mégsem|mégse|"
    r"hagyjuk|jó|úgy jó|legyen így)(?:[\s,]+(?:köszönöm|hagyjuk|rendben|"
    r"mentsd el|legyen így|kérlek))?[\s.!?…]*$", re.I
)
_QUOTED_ONLY = re.compile(r'\s*(?:"[^"]*"|„[^”]*”|“[^”]*”|«[^»]*»)[.!? ]*')
_HYPOTHETICAL = re.compile(r"^\s*ha\b[^.!?;]{0,300}\b(?:lenne|volna|lehetne)\b", re.I)

def assertion_turn(user_text: str) -> bool:
    """Questions, short challenges and uncertainty aren't new durable facts."""
    if not isinstance(user_text, str) or not user_text.strip():
        return False
    text = user_text.strip()
    if (_QUESTION.search(text) or _NON_ASSERTION.search(text)
            or _ACTION_HEAD.search(text) or _SHORT_REPLY.fullmatch(text)
            or _QUOTED_ONLY.fullmatch(text) or _HYPOTHETICAL.search(text)):
        return False
    if "?" in text and not re.search(r"\b(?:jegyezd\s+meg|emlékezz\s+rá)\b",
                                      text, re.I):
        return False
    return True


def credible_extracted_fact(fact: str) -> bool:
    if not isinstance(fact, str) or not fact.strip():
        return False
    return not _ABSENCE.search(fact)


# Narrow, fail-open optimization: only generic agenda questions without a
# named person, object, compound clause or reference to earlier conversation.
_AGENDA_ONLY = re.compile(
    r"^\s*(?:mi|mik|milyen események|milyen programok|milyen programjaim)"
    r"\s+(?:van|vannak|lesz|lesznek)\s+(?:(?:a|az)\s+)?"
    r"(?:naptárban|naptáramban|ma|mára|holnap|holnapra|hétvégén|jövő héten|"
    r"a következő két hétben|a következő héten|decemberben|januárban|februárban|"
    r"márciusban|áprilisban|májusban|júniusban|júliusban|augusztusban|"
    r"szeptemberben|októberben|novemberben)"
    r"(?:\s+a naptárban)?[?!. ]*$", re.I)


def live_agenda_only(text):
    return isinstance(text, str) and bool(_AGENDA_ONLY.fullmatch(text))


# Only standalone, unqualified commands on ordinary lighting entities qualify.
# Other devices, preferences, compound instructions and contextual follow-ups
# remain on the existing semantic path. This is intentionally conservative.
_LIGHT_CONTROL = re.compile(
    r"^\s*(?:kapcsold\s+(?:fel|le|be|ki)|oltsd\s+(?:el|le))\s+"
    r"(?:a|az)\s+(?:(?:nappali|konyhai|hálószobai|fürdőszobai|"
    r"garázsban\s+lévő|dolgozószobai|műhelyi)\s+)?"
    r"(?:lámpát|világítást|villanyt|fényt)[!.? ]*$", re.I)


# Ordinary room nouns only, not arbitrary named objects or possessives.
# No inferred entity, value or state: HA remains responsible for live tools.
_ROOM = r"(?:garázs|nappali|konyhá|hálószobá|fürdőszobá|dolgozószobá|műhely|előszobá|kamrá|folyosó|padlás|pincé|mosókonyhá)"
_ROOM_LOCATIVE = _ROOM + r"(?:ban|ben|n|on|en|ön)"
_ROOM_LIGHT_CONTROL = re.compile(
    r"\s*(?:kapcsold\s+(?:fel|le|be|ki)|oltsd\s+(?:el|le))\s+"
    r"(?:a|az)\s+" + _ROOM_LOCATIVE + r"\s+(?:a|az)\s+"
    r"(?:lámpát|világítást|villanyt|fényt)[!.? ]*", re.I)
_LIVE_TEMPERATURE = re.compile(
    r"\s*hány\s+fok\s+van\s+(?:a|az)\s+" + _ROOM_LOCATIVE
    + r"[?.! ]*", re.I)


def routine_control_only(text):
    return isinstance(text, str) and bool(
        _LIGHT_CONTROL.fullmatch(text) or _ROOM_LIGHT_CONTROL.fullmatch(text))


def live_temperature_only(text):
    return isinstance(text, str) and bool(_LIVE_TEMPERATURE.fullmatch(text))


def simple_preference_query(text):
    """Only a standalone named favourite-attribute question qualifies."""
    return isinstance(text, str) and bool(re.fullmatch(
        r"(?:mi|milyen)\s+[\w-]+(?:\s+[\w-]+)?\s+kedvenc\s+\w+[?!. ]*",
        text.strip(), re.I))
