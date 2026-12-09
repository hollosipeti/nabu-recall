"""HA adapter for proactive tasks; foundation only, no delivery."""
import logging
from .proactive_storage import StrictTaskStorage
from .proactive_store import TaskRegistry
from .proactive_retention import retention_days
from .proactive_events import EventManager
from .proactive_snapshot import SnapshotPublisher
from .proactive_config_channel import ConfigChannel

DOMAIN = "nabu_recall"
RUNTIME_KEY = "proactive_registries"
EVENT_KEY = "proactive_events"
SNAPSHOT_KEY = "proactive_publishers"
CONFIG_KEY = "proactive_config_channels"
_LOGGER = logging.getLogger(__name__)


def setup_registry(hass, entry):
    """No disk access or listeners at setup; use a separate per-entry store."""
    registries = hass.data.setdefault(DOMAIN, {}).setdefault(RUNTIME_KEY, {})
    if entry.entry_id in registries:
        return registries[entry.entry_id]
    manager = None
    publisher = None
    channel = None

    def changed():
        for component in (manager, publisher, channel):
            try:
                component.changed()
            except Exception:
                _LOGGER.warning("Nabu Recall proactive component refresh failed", exc_info=True)

    registry = TaskRegistry(
        StrictTaskStorage(hass, f"nabu_recall.proactive.{entry.entry_id}"),
        enabled=lambda: entry.options.get("proactive_enabled", False) is True,
        on_change=changed,
        history_days=lambda: retention_days(entry.options),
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
    for key in (CONFIG_KEY, EVENT_KEY, SNAPSHOT_KEY):
        component = hass.data.get(DOMAIN, {}).get(key, {}).pop(entry.entry_id, None)
        if component is not None:
            try:
                await component.close()
            except Exception:
                _LOGGER.warning("Nabu Recall proactive component unload failed", exc_info=True)
    hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {}).pop(entry.entry_id, None)
