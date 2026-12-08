"""Opt-in outbound configuration channel. No generic HA service access."""
import asyncio
import logging
import re
import aiohttp

from homeassistant.helpers.aiohttp_client import async_get_clientsession
from .proactive_config import read_config, apply_config
from .proactive_store import local_time_to_iso
from .proactive_people import display_name

_LOGGER = logging.getLogger(__name__)


class ConfigChannel:
    def __init__(self, hass, entry, registry=None):
        self.hass = hass
        self.entry = entry
        self.registry = registry
        self._job = None
        self._closed = False

    def changed(self):
        if self._closed:
            return
        if self.entry.options.get("proactive_app_edit") is True:
            if self._job is None or self._job.done():
                self._job = self.hass.async_create_background_task(self._run(), "Nabu Recall APP config")
        elif self._job is not None:
            self._job.cancel()

    async def _handle(self, data):
        if not isinstance(data, dict) or not isinstance(data.get("id"), str):
            raise ValueError("Invalid request")
        result = {"id": data["id"]}
        try:
            if self.entry.options.get("proactive_app_edit") is not True:
                raise PermissionError("APP editing disabled")
            if data.get("operation") == "read" and set(data) == {"id", "operation"}:
                result["config"] = read_config(self.hass, self.entry)
            elif data.get("operation") == "save" and set(data) == {"id", "operation", "revision", "values"}:
                result["config"] = apply_config(self.hass, self.entry, data["revision"], data["values"])
            elif data.get("operation") == "tasks" and set(data) == {"id", "operation", "status", "offset"}:
                if self.registry is None:
                    raise RuntimeError("Registry unavailable")
                result["page"] = await self.registry.admin_page(data["status"], data["offset"], self.hass.config.time_zone)
                for task in result["page"]["tasks"]:
                    if task.get("recipient") and task["recipient"].startswith("person."):
                        task["recipient_name"] = display_name(self.hass, task["recipient"])
            elif data.get("operation") == "task_change":
                required = {"id", "operation", "task_id", "revision", "action"}
                if not required <= data.keys() or data.keys() - required - {"message", "at"}:
                    raise ValueError("Invalid request fields")
                if not isinstance(data["task_id"], str) or not re.fullmatch(r"[a-f0-9]{32}", data["task_id"]):
                    raise ValueError("Invalid task ID")
                if not isinstance(data["revision"], str) or not re.fullmatch(r"[a-f0-9]{64}", data["revision"]):
                    raise ValueError("Invalid task revision")
                if data["action"] != "edit" and set(data) != required:
                    raise ValueError("Unexpected fields")
                if self.registry is None:
                    raise RuntimeError("Registry unavailable")
                result["changed"] = await self.registry.admin_change(data["task_id"], data["revision"],
                    data["action"], data.get("message"),
                    local_time_to_iso(data["at"], self.hass.config.time_zone) if "at" in data else None)
            else:
                raise ValueError("Unknown operation")
        except RuntimeError:
            result["error"] = "conflict"
        except PermissionError:
            result["error"] = "disabled"
        except (ValueError, KeyError, TypeError):
            result["error"] = "invalid"
        return result

    async def _run(self):
        delay = 2
        try:
            while not self._closed and self.entry.options.get("proactive_app_edit") is True:
                try:
                    session = async_get_clientsession(self.hass)
                    url = self.entry.data["url"].rstrip("/") + "/bridge/proactive_config_channel"
                    # Bound only the handshake, not the long-lived connection.
                    async with asyncio.timeout(10):
                        ws = await session.ws_connect(url, headers={"X-Recall-Token": self.entry.data["token"]},
                                                      heartbeat=30, max_msg_size=65536,
                                                      timeout=aiohttp.ClientWSTimeout(ws_close=5))
                    async with ws:
                        await ws.send_json({"entry_id": self.entry.entry_id})
                        delay = 2
                        async for message in ws:
                            if message.type != aiohttp.WSMsgType.TEXT:
                                break
                            if self.entry.options.get("proactive_app_edit") is not True:
                                break
                            await ws.send_json(await self._handle(message.json()))
                except asyncio.CancelledError:
                    raise
                except Exception:
                    _LOGGER.debug("Nabu Recall APP configuration channel unavailable")
                await asyncio.sleep(delay)
                delay = min(delay * 2, 60)
        finally:
            self._job = None
            # Re-enable may race with cancellation of the previous task.
            if not self._closed and self.entry.options.get("proactive_app_edit") is True:
                self.changed()

    async def close(self):
        self._closed = True
        if self._job is not None:
            self._job.cancel()
            await asyncio.gather(self._job, return_exceptions=True)
