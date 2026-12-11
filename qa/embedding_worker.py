"""Dev-only bounded background indexer. No APP imports or automatic startup."""
import asyncio
from dataclasses import dataclass
import logging

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class BatchResult:
    requested: int
    stored: int
    stale: int


class EmbeddingWorker:
    """One encoder batch at a time; SQLite remains on the owning event loop.

    Call run() from the Store's event loop, and stop() before closing the DB.
    The encoder must be a synchronous callable with no DB access. A future
    runtime must arbitrate foreground inference with this same encoder.
    """

    def __init__(self, cache, encode, *, arbiter=None, batch_size=8, pause=0.1,
                 idle_interval=2.0, error_interval=10.0):
        if type(batch_size) is not int or not 1 <= batch_size <= 32:
            raise ValueError("Invalid worker batch size")
        if not (0 < pause <= 60 and 0 < idle_interval <= 3600
                and 0 < error_interval <= 3600):
            raise ValueError("Invalid worker intervals")
        self.cache = cache
        self.encode = encode
        self.arbiter = arbiter
        self.batch_size = batch_size
        self.pause = pause
        self.idle_interval = idle_interval
        self.error_interval = error_interval
        self._stop = asyncio.Event()
        self._running = False
        self._inference = None
        self._audit_cursor = None

    def stop(self):
        """Graceful stop: no further DB writes after the current inference."""
        self._stop.set()

    async def _delay(self, seconds):
        try:
            await asyncio.wait_for(self._stop.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass

    def _infer(self, snapshots):
        # Materialize lazy encoder output in the worker thread, not the loop.
        return [tuple(vector) for vector in
                self.encode(["passage: " + s.text for s in snapshots])]

    async def _batch(self):
        if self._stop.is_set():
            return BatchResult(0, 0, 0)
        snapshots = self.cache.pending(limit=self.batch_size)
        if not snapshots:
            return BatchResult(0, 0, 0)
        if self.arbiter is None:
            work = asyncio.to_thread(self._infer, snapshots)
        else:
            work = self.arbiter.infer(["passage: " + s.text for s in snapshots])
        self._inference = asyncio.create_task(work)
        try:
            vectors = await asyncio.shield(self._inference)
        except asyncio.CancelledError:
            # Cancelling an asyncio waiter cannot stop native inference.
            # Do not publish results; wait for the in-flight thread on normal
            # cancellation. A second cancellation still cannot permit restart.
            self.stop()
            try:
                await asyncio.shield(self._inference)
            except Exception:
                pass
            raise
        finally:
            if self._inference.done():
                self._inference = None
        if self._stop.is_set():
            return BatchResult(len(snapshots), 0, 0)
        if len(vectors) != len(snapshots):
            raise ValueError("Incomplete embedding batch")
        # Validate all vectors before publishing any part of a malformed batch.
        for vector in vectors:
            self.cache._encode(vector)
        stored = 0
        for snapshot, vector in zip(snapshots, vectors):
            if self._stop.is_set():
                break
            stored += int(self.cache.put(snapshot, vector))
            # Give foreground work a chance between short DB transactions.
            await asyncio.sleep(0)
        return BatchResult(len(snapshots), stored, len(snapshots) - stored)

    async def run(self):
        if self._running or self._inference is not None:
            raise RuntimeError("Embedding worker already active")
        if self._stop.is_set():
            return
        self._running = True
        try:
            while not self._stop.is_set():
                try:
                    batch = await self._batch()
                    if not batch.requested:
                        self._audit_cursor, removed = self.cache.repair_page(
                            after=self._audit_cursor, limit=self.batch_size)
                        delay = self.pause if removed or self._audit_cursor else self.idle_interval
                    else:
                        delay = self.pause
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    # No source text, identifiers, vectors or exception message.
                    LOG.warning("Embedding batch failed: %s", type(exc).__name__)
                    delay = self.error_interval
                await self._delay(delay)
        finally:
            self._running = False
