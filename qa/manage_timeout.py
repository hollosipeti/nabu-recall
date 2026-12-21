"""Offline wall-clock reproduction. Select APP via PYTHONPATH. Loopback only."""
import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

from aiohttp import ClientSession, ClientTimeout, web
from aiohttp.test_utils import TestServer

class Loopback(TestServer):
    async def _make_runner(self, **kwargs):
        return web.AppRunner(self.app, handler_cancellation=False)


DELAYS = {"planner": (0, 18, 0), "review": (0, .02, 9), "bridge": (5, 15.1, 6.4)}
COMMON = dict(scope="fields", object_ids=[1, 2], removed=1, target="próbakábelem")
PLAN = dict(COMMON, operations=[dict(action="delete", id=2)])
REVIEW = dict(COMMON, attributes=2, rows=[dict(id=2, anchor="próbakábelem", after=None)])


async def run(case, root):
    os.environ["DB_PATH"] = str(root / "test.db")
    import server
    from store import Store
    server.ai = server.AI("synthetic")
    server.token = "synthetic"
    server.store.apply([dict(action="add", fact=f) for f in (
        "A Recall próbakábelem sárga.", "A Recall próbakábelem a garázs alsó polcán van.",
        "A tesztcsavarhúzóm narancssárga.")])
    reader = Store(root / "test.db")
    assert reader.db.execute("PRAGMA cipher_version").fetchone()[0]

    def rows():
        return [tuple(r) for r in reader.db.execute("SELECT * FROM memories ORDER BY id")]

    original = rows()
    wait, plan, review = DELAYS[case]
    loop = asyncio.get_running_loop()
    calls = []
    bridge_limit = []
    done = asyncio.Event()
    drained = asyncio.Event()

    async def provider(request):
        await request.read()
        calls.append(loop.time() - start)
        first = len(calls) == 1
        await asyncio.sleep(plan if first else review)
        if not first or case == "planner":
            drained.set()
        answer = json.dumps(PLAN if first else REVIEW)
        return web.json_response({"choices": [{"message": {"content": answer}}]})

    async def manage(request):
        try:
            return await server.manage(request)
        finally:
            done.set()

    model, bridge = web.Application(), web.Application(middlewares=[server.authorization])
    model.router.add_post("/", provider)
    bridge.router.add_post("/bridge/manage", manage)
    async with Loopback(model) as mock, Loopback(
            bridge) as app, ClientSession(timeout=ClientTimeout(total=25)) as client:
        post = ClientSession.post

        def local(session, url, **kwargs):
            return post(session, mock.make_url("/"), **kwargs)

        if wait:
            await server.lock.acquire()
            loop.call_later(wait, server.lock.release)
        start = loop.time()
        if case == "bridge":
            loop.call_at(start + 25, lambda: bridge_limit.append(rows()))
        with patch.object(ClientSession, "post", local):
            try:
                async with post(client, app.make_url("/bridge/manage"),
                                headers={"X-Recall-Token": server.token},
                                json={"utterance": "Felejtsd el, hogy hol van a próbakábelem!"}) as response:
                    status = (await response.json())["status"]
            except TimeoutError:
                status = "client_timeout"
            elapsed = loop.time() - start
            at_timeout = rows()
            await asyncio.wait_for(done.wait(), 5)
            if len(calls) == 2 or case == "planner":
                await asyncio.wait_for(drained.wait(), 5)
            final = rows()
            reader.db.close()
            reader = Store(root / "test.db")
            reopened = rows()
            reader.db.close()
            server.store.db.close()
            print(server.state["version"], case, status, round(elapsed, 3),
                  "call_starts", [round(x, 3) for x in calls],
                  "ids", [[r[0] for r in snapshot] for snapshot in (original, at_timeout, final)],
                  "unchanged", at_timeout == original, final == original,
                  "at_25", [sample == original for sample in bridge_limit],
                  "reopen", reopened == original, flush=True)
            assert len(original) == 3 and status in ("error", "client_timeout")
            assert len(calls) == (1 if case == "planner" else 2)
            if case == "bridge":
                assert bridge_limit == [original]
            assert original == at_timeout == final == reopened


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        asyncio.run(run(sys.argv[1], Path(directory)))
