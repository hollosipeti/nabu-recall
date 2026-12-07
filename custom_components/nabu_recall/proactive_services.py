"""Admin-only diagnostic CRUD actions. Never deliver reminders."""
import voluptuous as vol
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.service import async_register_admin_service
from .proactive import DOMAIN, RUNTIME_KEY, SNAPSHOT_KEY

SERVICES = ("proactive_create", "proactive_list", "proactive_update", "proactive_delete")
BASE = {vol.Optional("entry_id"): str}
FIELDS = {vol.Required("message"): str, vol.Required("trigger"): dict}
RECIPIENT_FIELDS = {vol.Optional("recipient"): str, vol.Optional("allow_shared_voice", default=False): bool, vol.Optional("deliver_enabled", default=False): bool, vol.Optional("start_conversation", default=False): bool}


def register_services(hass):
    if hass.services.has_service(DOMAIN, SERVICES[0]):
        return

    async def handle(call):
        registries = hass.data.get(DOMAIN, {}).get(RUNTIME_KEY, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(registries) == 1:
            entry_id = next(iter(registries))
        registry = registries.get(entry_id)
        if registry is None:
            raise HomeAssistantError("Select a loaded Nabu Recall entry")
        try:
            if call.service in ("proactive_create", "proactive_update") and call.data["trigger"].get("type") == "travel":
                raise ValueError("Use the dedicated travel creation action")
            if call.service == "proactive_create":
                task_id = await registry.create(call.data["message"], call.data["trigger"], call.data.get("recipient"), call.data["allow_shared_voice"], call.data["deliver_enabled"], call.data["start_conversation"])
                return {"id": task_id, "status": "pending", "delivery_requested": call.data.get("deliver_enabled", False)} if call.return_response else None
            if call.service == "proactive_list":
                return {"tasks": await registry.list_tasks()}
            task_id = call.data["task_id"]
            if call.service == "proactive_update":
                await registry.update(task_id, call.data["message"], call.data["trigger"])
                return {"id": task_id, "status": "pending", "delivery_enabled": False} if call.return_response else None
            await registry.delete(task_id)
            return {"id": task_id, "status": "deleted"} if call.return_response else None
        except (ValueError, KeyError, RuntimeError, OSError) as exc:
            raise HomeAssistantError("Proactive task operation failed") from exc

    async def refresh_snapshot(call):
        publishers = hass.data.get(DOMAIN, {}).get(SNAPSHOT_KEY, {})
        entry_id = call.data.get("entry_id")
        if entry_id is None and len(publishers) == 1:
            entry_id = next(iter(publishers))
        publisher = publishers.get(entry_id)
        if publisher is None:
            raise HomeAssistantError("Select a loaded Nabu Recall entry")
        publisher.changed()

    async_register_admin_service(hass, DOMAIN, "proactive_refresh_snapshot",
                                 refresh_snapshot, schema=vol.Schema(BASE))

    schemas = (
        {**BASE, **FIELDS, **RECIPIENT_FIELDS},
        BASE,
        {**BASE, **FIELDS, vol.Required("task_id"): str},
        {**BASE, vol.Required("task_id"): str},
    )
    for name, schema in zip(SERVICES, schemas):
        async_register_admin_service(hass, DOMAIN, name, handle,
                                     schema=vol.Schema(schema),
                                     supports_response=(SupportsResponse.ONLY if name == "proactive_list" else SupportsResponse.OPTIONAL))
