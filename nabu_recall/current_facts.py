"""Prefer confirmed durable facts over 45-day dialogue for current preferences.

Narrow opt-in: only unambiguous named-person preference questions, not
conversation-history queries. Historical journal is never deleted or changed.
"""
import re
import unicodedata

PREFERENCE = re.compile(
    r"\b(?:kedvenc(?:e|ét|ei|ei[tr]|\w*)?|szeret\s+(?:inni|enni))\b", re.I
)
HISTORY = re.compile(
    r"\b(?:korábban|régebben|tegnap|múltkor|"
    r"beszéltünk|mondtam|mondtad|emlékszel|régen)\b", re.I
)
# A fast authoritative answer is only safe for a complete standalone
# question about one named person and one exact attribute.
_NAME = r"[^\W\d_]+(?:-[^\W\d_]+)*(?:\s+[^\W\d_]+(?:-[^\W\d_]+)*)?"
_ATTR = r"[^\W\d_]+"
_WH = r"(?:mi|milyen|mit)"
_NOW = r"(?:most|jelenleg)"
_QUERIES = (
    (re.compile(rf"{_WH}\s+(?:{_NOW}\s+)?(?:a\s+|az\s+)?(?P<name>{_NAME})\s+kedvenc\s+(?P<attr>{_ATTR})(?:\s+{_NOW})?", re.I), False),
    (re.compile(rf"{_WH}\s+(?P<name>{_NAME})(?:nak|nek)\s+(?:a|az)\s+kedvenc\s+(?P<attr>{_ATTR})(?:\s+{_NOW})?", re.I), True),
    (re.compile(rf"{_WH}\s+(?:a|az)\s+kedvenc\s+(?P<attr>{_ATTR})\s+(?P<name>{_NAME})(?:nak|nek)(?:\s+{_NOW})?", re.I), True),
    (re.compile(rf"(?P<name>{_NAME})(?:nak|nek)\s+{_WH}\s+(?:a|az)\s+kedvenc\s+(?P<attr>{_ATTR})(?:\s+{_NOW})?", re.I), True),
)
_NON_NAME = re.compile(r"\b(?:és|vagy|volt|lesz|lenne|most|jelenleg|mi|milyen|mit|a|az|szerinted|kedvenc)\b", re.I)
_UNCERTAIN_FACT = re.compile(r"\b(?:volt|lesz|lenne|volna|talán|valószínűleg|állítólag|nem\s+ismert|nincs\s+megadva|ismeretlen|lehet,?\s+hogy)\b", re.I)


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c))


def _preference_query(query):
    if not isinstance(query, str) or HISTORY.search(query):
        return None
    text = " ".join(query.strip().rstrip("?!. ").split())
    for pattern, _ in _QUERIES:
        match = pattern.fullmatch(text)
        if match and not _NON_NAME.search(match["name"]):
            return fold(match["name"]), fold(match["attr"])
    return None


def current_preference_subject(query):
    """Return a precisely named subject, or None to preserve normal retrieval."""
    parsed = _preference_query(query)
    return parsed[0] if parsed else None


def authoritative_preferences(query, memories):
    """Only direct matching subject/attribute facts authorize the shortcut.

    Unknown grammar or conflicting records preserve semantic retrieval, rather
    than selecting a possibly unrelated value or guessing the latest value.
    """
    parsed = _preference_query(query)
    if parsed is None:
        return None
    name, attribute = parsed
    subject = re.escape(name)
    attr = re.escape(attribute)
    owner = subject + r"(?:(?:nak|nek)\s+(?:a|az))?"
    relation = owner + r"\s+kedvenc\s+" + attr + r"(?:\s+|:\s*)"
    direct = re.compile(r"^(?:(?:a|az)\s+)?" + relation + r"(\S.*)$")
    embedded_relation = re.compile(r"(?<!\w)" + relation)
    mentioned_owner = re.compile(r"(?<!\w)" + subject + r"(?:nak|nek)?(?!\w)")
    other_direct = re.compile(r"^(?:(?:a|az)\s+)?" + _NAME + r"\s+kedvenc\s+" + _ATTR + r"(?:\s+|:)")
    result = []
    ambiguous = False
    for item in memories:
        fact = item.get("fact", "")
        if not isinstance(fact, str):
            continue
        normalized = fold(fact.strip())
        match = direct.fullmatch(normalized)
        if match:
            # Historical, hypothetical and uncertain values are not current
            # authoritative evidence. Complex multi-assertion records belong
            # on the semantic path instead of the current-only shortcut.
            if HISTORY.search(fact) or _UNCERTAIN_FACT.search(fact):
                continue
            if re.search(r"[,;]|[.!?]\s+\S|\b(?:nem|de|hanem|illetve)\b", match[1]):
                ambiguous = True
                continue
            result.append(item)
        elif embedded_relation.search(normalized):
            # A matching assertion may follow another person's assertion.
            # Do not discard the whole record as an unrelated preference.
            ambiguous = True
        elif (mentioned_owner.search(normalized)
                and re.search(r"(?<!\w)" + attr + r"(?!\w)", normalized)
                and PREFERENCE.search(fact)
                and (not other_direct.match(normalized)
                     or re.match(r"^(?:(?:a|az)\s+)?kedvenc\b", normalized))):
            ambiguous = True
    if ambiguous or len(result) > 1:
        return None
    return result


def current_ownership_question(query):
    """Narrow standalone current ownership read, not history or a mixed action.

    Do not enumerate object names. Outside this form keep semantic retrieval.
    """
    if not isinstance(query, str) or HISTORY.search(query):
        return False
    return bool(re.fullmatch(
        r"\s*(?:milyen|melyik|hány)\s+(?:(?:most|jelenleg)\s+)?"
        r"[\w-]+(?:am|em|om|öm|ám|ém|óm|őm|aim|eim|im)\s+(?:van|vannak)"
        r"(?:\s+(?:most|jelenleg))?[?!. ]*", query, re.I))
