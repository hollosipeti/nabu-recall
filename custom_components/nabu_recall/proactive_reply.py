"""Interpret only the direct answer to a native reminder question."""
import re

MAX_SNOOZES = 3
MAX_MINUTES = 120
WORDS = {
    "egy": 1, "két": 2, "kettő": 2, "három": 3, "négy": 4, "öt": 5,
    "hat": 6, "hét": 7, "nyolc": 8, "kilenc": 9, "tíz": 10,
    "tizenöt": 15, "húsz": 20, "huszonöt": 25, "harminc": 30,
    "negyven": 40, "negyvenöt": 45, "ötven": 50, "hatvan": 60,
    "kilencven": 90, "százhúsz": 120,
}
ACK = {"rendben", "megcsináltam", "kész", "kész vagyok", "nyugtázom",
       "rendben, megcsináltam", "rendben megcsináltam", "köszönöm, megcsináltam"}


def parse_reply(text):
    if not isinstance(text, str) or len(text) > 160:
        return None
    text = " ".join(text.casefold().strip(" !?.").split())
    if text in ACK:
        return ("acknowledge", None)
    match = re.fullmatch(r"(?:kérlek,? )?(?:szólj(?: újra| megint)?|emlékeztess(?: újra| megint)?|halaszd el) (\d{1,3}|[a-záéíóöőúüű]+) perc(?:cel)? (?:múlva|későbbre)", text)
    if not match:
        return None
    value = match[1]
    minutes = int(value) if value.isascii() and value.isdigit() else WORDS.get(value)
    if minutes is not None and 1 <= minutes <= MAX_MINUTES:
        return ("snooze", minutes)
    return None
