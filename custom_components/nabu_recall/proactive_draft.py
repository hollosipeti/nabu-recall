"""Short-lived clarification state; never persisted or shared across sessions."""
from time import monotonic
from copy import deepcopy
import re

TTL = 120
MAX_DRAFTS = 32


class Drafts:
    def __init__(self):
        self._items = {}

    def _prune(self):
        now = monotonic()
        for key, value in list(self._items.items()):
            if value["expires"] <= now:
                self._items.pop(key, None)

    def put(self, key, operation, question, original, recipient=None, trigger=None, missing=None, relative_time=None, semantic_travel=None, offered_recipient=None, spoken_question=None):
        if not key or operation != "create" or not question or len(original) > 1600:
            return False
        self._prune()
        self._items.pop(key, None)
        while len(self._items) >= MAX_DRAFTS:
            self._items.pop(next(iter(self._items)))
        self._items[key] = {"operation": operation, "question": question,
                            "original": original, "recipient": recipient, "trigger": deepcopy(trigger), "missing": missing,
                            "relative_time": deepcopy(relative_time), "semantic_travel": semantic_travel,
                            "offered_recipient": offered_recipient, "spoken_question": spoken_question,
                            "expires": monotonic() + TTL}
        return True

    def put_confirmation(self, key, proposal):
        if not key:
            return False
        self._prune()
        self._items.pop(key, None)
        while len(self._items) >= MAX_DRAFTS:
            self._items.pop(next(iter(self._items)))
        self._items[key] = {"operation": "confirm", "proposal": deepcopy(proposal),
                            "expires": monotonic() + TTL}
        return True

    def take(self, key):
        self._prune()
        return self._items.pop(key, None)

    def clear(self):
        self._items.clear()


def session_key(user_input, conversation_id):
    """Require a conversation and a known endpoint or authenticated user."""
    user = getattr(user_input.context, "user_id", None)
    device = getattr(user_input, "device_id", None)
    satellite = getattr(user_input, "satellite_id", None)
    if not conversation_id or not (user or device or satellite):
        return None
    return (conversation_id, user, device, satellite)


def normalize_reply(text):
    """Normalize punctuation in a short standalone reply, not its meaning."""
    if not isinstance(text, str) or len(text) > 160:
        return ""
    return " ".join(re.sub(r"[,;.!?…]+", " ", text.casefold()).split())


def is_affirmative(text):
    """Common short answer to a concrete yes/no question, not a missing value."""
    return isinstance(text, str) and "?" not in text and normalize_reply(text) in {
        "igen", "igen kérlek", "igen köszönöm", "igen úgy jó", "igen legyen így",
        "rendben", "rendben köszönöm", "mehet", "igen mehet", "oké", "persze",
        "biztos", "biztosan", "igen biztos", "igen biztosan", "persze hogy igen",
        "megerősítem", "jóváhagyom", "igen jóváhagyom", "igen megerősítem",
        "jóváhagyom köszönöm", "jó legyen így", "legyen így", "úgy jó",
    }


def is_cancel(text):
    """Explicit cancellation of the pending request, not a stored-task delete."""
    return isinstance(text, str) and "?" not in text and normalize_reply(text) in {
        "nem", "ne", "mégsem", "mégse", "hagyd", "hagyjuk",
        "ne mentsd", "ne mentsd el", "ne mentsd el az emlékeztetőt",
        "töröld a kérést", "vond vissza a kérést", "felejtsd el ezt a kérést",
        "mégsem hagyjuk", "mégse hagyjuk", "nem köszönöm", "nem kérem",
        "inkább ne", "most mégsem", "most mégsem kérem", "mégsem kérem",
        "hagyjuk az egészet", "kérlek ne mentsd el", "ne emlékeztess",
    }


def is_undecided(text):
    """Only clearly noncommittal replies can retain an unchanged proposal."""
    return normalize_reply(text) in {
        "talán", "nem tudom", "még nem tudom", "még gondolkodom",
        "egy pillanat", "várj egy kicsit", "még nem döntöttem",
        "nem biztos", "nem vagyok biztos benne", "még gondolkodom rajta",
    }
