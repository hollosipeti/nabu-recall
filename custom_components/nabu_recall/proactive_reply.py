"""Interpret only the direct answer to a native reminder question."""
import re
from .proactive_relative_time import _NUMBERS
from .proactive_draft import is_affirmative

MAX_SNOOZES = 3
MAX_MINUTES = 120
# Reuse the existing Hungarian number vocabulary.
WORDS = {**_NUMBERS, "százhúsz": 120}

ACK = {"rendben", "megcsináltam", "kész", "kész vagyok", "nyugtázom",
       "rendben, megcsináltam", "rendben megcsináltam", "köszönöm, megcsináltam"}


def parse_reply(text):
    if not isinstance(text, str) or len(text) > 160 or "?" in text:
        return None
    text = " ".join(text.casefold().strip(" !?.").split())
    if text in ACK or is_affirmative(text) or text in {"köszönöm", "értem", "értettem", "vettem", "oké köszönöm", "rendben köszönöm"}:
        return ("acknowledge", None)
    match = re.fullmatch(r"(?:kérlek,? )?(?:szólj(?: újra| megint)?|emlékeztess(?: újra| megint)?|halaszd el) (\d{1,3}|[a-záéíóöőúüű]+) perc(?:cel)? (?:múlva|későbbre)", text)
    if not match:
        return None
    value = match[1]
    minutes = int(value) if value.isascii() and value.isdigit() else WORDS.get(value)
    if minutes is not None and 1 <= minutes <= MAX_MINUTES:
        return ("snooze", minutes)
    return None
