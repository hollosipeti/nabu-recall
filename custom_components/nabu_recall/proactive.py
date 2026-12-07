"""HA adapter for proactive tasks; foundation only, no delivery."""
from homeassistant.helpers.storage import Store
from .proactive_store import TaskRegistry

DOMAIN = "nabu_recall"
RUNTIME_KEY = "proactive_registries"


def setup_registry(hass, entry):
    """No disk access or listeners at setup; use a separate per-entry store."""
    registries = hass.data.setdefault(DOMAIN, {}).setdefault(RUNTIME_KEY, {})
    if entry.entry_id in registries:
        return registries[entry.entry_id]
    registry = TaskRegistry(
        Store(hass, 1, f"nabu_recall.proactive.{entry.entry_id}", private=True, atomic_writes=True),
        enabled=lambda: entry.options.get("proactive_enabled", False) is True,
    )
    registries[entry.entry_id] = registry
    return registry


def unload_registry(hass, entry):
    hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {}).pop(entry.entry_id, None)
