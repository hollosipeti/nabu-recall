"""HA adapter for proactive tasks; foundation only, no delivery."""
from homeassistant.helpers.storage import Store
from .proactive_store import TaskRegistry
from .proactive_events import EventManager
from .proactive_snapshot import SnapshotPublisher
from .proactive_config_channel import ConfigChannel

DOMAIN = "nabu_recall"
RUNTIME_KEY = "proactive_registries"
EVENT_KEY = "proactive_events"
SNAPSHOT_KEY = "proactive_publishers"
CONFIG_KEY = "proactive_config_channels"


def setup_registry(hass, entry):
    """No disk access or listeners at setup; use a separate per-entry store."""
    registries = hass.data.setdefault(DOMAIN, {}).setdefault(RUNTIME_KEY, {})
    if entry.entry_id in registries:
        return registries[entry.entry_id]
    manager = None
    publisher = None
    channel = None

    def changed():
        manager.changed()
        publisher.changed()
        channel.changed()

    registry = TaskRegistry(
        Store(hass, 1, f"nabu_recall.proactive.{entry.entry_id}", private=True, atomic_writes=True),
        enabled=lambda: entry.options.get("proactive_enabled", False) is True,
        on_change=changed,
    )
    channel = ConfigChannel(hass, entry, registry)
    manager = EventManager(hass, entry, registry)
    publisher = SnapshotPublisher(hass, entry, registry)
    hass.data[DOMAIN].setdefault(SNAPSHOT_KEY, {})[entry.entry_id] = publisher
    hass.data[DOMAIN].setdefault(CONFIG_KEY, {})[entry.entry_id] = channel
    registries[entry.entry_id] = registry
    hass.data[DOMAIN].setdefault(EVENT_KEY, {})[entry.entry_id] = manager
    async def options_changed(hass, entry):
        changed()
    entry.async_on_unload(entry.add_update_listener(options_changed))
    changed()
    return registry


async def unload_registry(hass, entry):
    channel = hass.data.get(DOMAIN, {}).get(CONFIG_KEY, {}).pop(entry.entry_id, None)
    if channel is not None:
        await channel.close()
    publisher = hass.data.get(DOMAIN, {}).get(SNAPSHOT_KEY, {}).pop(entry.entry_id, None)
    if publisher is not None:
        await publisher.close()
    manager = hass.data.get(DOMAIN, {}).get(EVENT_KEY, {}).pop(entry.entry_id, None)
    if manager is not None:
        await manager.close()
    hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {}).pop(entry.entry_id, None)
