"""HA adapter for proactive tasks; foundation only, no delivery."""
from homeassistant.helpers.storage import Store
from .proactive_store import TaskRegistry
from .proactive_events import EventManager

DOMAIN = "nabu_recall"
RUNTIME_KEY = "proactive_registries"
EVENT_KEY = "proactive_events"


def setup_registry(hass, entry):
    """No disk access or listeners at setup; use a separate per-entry store."""
    registries = hass.data.setdefault(DOMAIN, {}).setdefault(RUNTIME_KEY, {})
    if entry.entry_id in registries:
        return registries[entry.entry_id]
    manager = None
    registry = TaskRegistry(
        Store(hass, 1, f"nabu_recall.proactive.{entry.entry_id}", private=True, atomic_writes=True),
        enabled=lambda: entry.options.get("proactive_enabled", False) is True,
        on_change=lambda: manager.changed(),
    )
    manager = EventManager(hass, entry, registry)
    registries[entry.entry_id] = registry
    hass.data[DOMAIN].setdefault(EVENT_KEY, {})[entry.entry_id] = manager
    async def options_changed(hass, entry):
        manager.changed()
    entry.async_on_unload(entry.add_update_listener(options_changed))
    manager.changed()
    return registry


async def unload_registry(hass, entry):
    manager = hass.data.get(DOMAIN, {}).get(EVENT_KEY, {}).pop(entry.entry_id, None)
    if manager is not None:
        await manager.close()
    hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {}).pop(entry.entry_id, None)
