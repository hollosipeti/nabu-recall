"""APP-side WebSocket broker. No HA access credentials in the browser."""
import asyncio
import re
import secrets
from aiohttp import web, WSMsgType


class ConfigChannels:
    def __init__(self):
        self._connections = {}
        self._pending = {}

    async def connect(self, request):
        # The existing bridge middleware authenticates before upgrade.
        ws = web.WebSocketResponse(heartbeat=30, max_msg_size=262144)
        await ws.prepare(request)
        entry = None
        try:
            hello = await ws.receive_json(timeout=5)
            if not isinstance(hello, dict) or set(hello) != {"entry_id"}:
                return ws
            entry = hello["entry_id"]
            if not isinstance(entry, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,80}", entry):
                entry = None
                return ws
            if entry in self._connections or len(self._connections) >= 16:
                return ws
            self._connections[entry] = ws
            async for message in ws:
                if message.type != WSMsgType.TEXT:
                    break
                data = message.json()
                if not isinstance(data, dict):
                    break
                pending = self._pending.get(entry)
                if pending and data.get("id") == pending[0] and not pending[1].done():
                    pending[1].set_result(data)
        except (ValueError, TypeError, asyncio.TimeoutError):
            pass
        finally:
            if self._connections.get(entry) is ws:
                self._connections.pop(entry, None)
                pending = self._pending.get(entry)
                if pending and not pending[1].done():
                    pending[1].set_exception(ConnectionError("HA disconnected"))
            await ws.close()
        return ws

    def entries(self):
        return sorted(self._connections)

    async def request(self, entry, operation, **payload):
        ws = self._connections.get(entry)
        if ws is None or ws.closed or entry in self._pending:
            raise ConnectionError("HA channel unavailable or busy")
        request_id = secrets.token_hex(16)
        future = asyncio.get_running_loop().create_future()
        self._pending[entry] = (request_id, future)
        try:
            async with asyncio.timeout(8):
                await ws.send_json({"id": request_id, "operation": operation, **payload})
                return await future
        finally:
            self._pending.pop(entry, None)
            if not future.done():
                future.cancel()

    async def close(self):
        await asyncio.gather(*(ws.close() for ws in list(self._connections.values())), return_exceptions=True)
