"""Short-lived clarification state; never persisted or shared across sessions."""
from time import monotonic
from copy import deepcopy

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

    def put(self, key, operation, question, original, recipient=None, trigger=None, missing=None, relative_time=None):
        if not key or operation != "create" or not question or len(original) > 1600:
            return False
        self._prune()
        self._items.pop(key, None)
        while len(self._items) >= MAX_DRAFTS:
            self._items.pop(next(iter(self._items)))
        self._items[key] = {"operation": operation, "question": question,
                            "original": original, "recipient": recipient, "trigger": deepcopy(trigger), "missing": missing,
                            "relative_time": deepcopy(relative_time), "expires": monotonic() + TTL}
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


def is_cancel(text):
    return text.casefold().strip(" !?.") in {"mégsem", "hagyd", "ne mentsd", "töröld a kérést"}
