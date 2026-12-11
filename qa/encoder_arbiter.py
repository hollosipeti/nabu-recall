"""Dev-only shared encoder with foreground priority and cancellation safety."""
import asyncio


class EncoderBusy(RuntimeError):
    """Foreground admission failed; callers should use the existing fallback."""


class EncoderArbiter:
    """One native inference at a time; foreground waiters precede background.

    An already running native batch cannot be preempted. The caller must choose
    a bounded background batch size. A cancelled/timed-out caller does not
    release the model until its actual native work has ended. Event-loop owned.
    """
    def __init__(self, encode, *, max_foreground=4):
        if type(max_foreground) is not int or not 1 <= max_foreground <= 32:
            raise ValueError("Invalid foreground queue cap")
        self.encode = encode
        self.max_foreground = max_foreground
        self._active = None
        self._foreground = 0
        self._changed = asyncio.Event()
        self._closed = False

    def _finished(self, task):
        # Retrieve abandoned exceptions without logging request content.
        if not task.cancelled():
            task.exception()
        if self._active is task:
            self._active = None
            self._changed.set()

    def _infer(self, texts):
        return [tuple(vector) for vector in self.encode(texts)]

    async def infer(self, texts, *, foreground=False, wait_timeout=None):
        if self._closed:
            raise EncoderBusy("Encoder closed")
        if not isinstance(texts, (list, tuple)) or not 1 <= len(texts) <= 32:
            raise ValueError("Invalid inference batch")
        texts = tuple(texts)
        if not all(isinstance(text, str) and text.strip() for text in texts):
            raise ValueError("Invalid encoder input")
        if wait_timeout is not None and not 0 < wait_timeout <= 60:
            raise ValueError("Invalid admission timeout")
        if foreground:
            if self._foreground >= self.max_foreground:
                raise EncoderBusy("Foreground queue full")
            self._foreground += 1
        deadline = (asyncio.get_running_loop().time() + wait_timeout
                    if wait_timeout is not None else None)
        try:
            while self._active is not None or (not foreground and self._foreground):
                if self._closed:
                    raise EncoderBusy("Encoder closed")
                self._changed.clear()
                try:
                    if deadline is None:
                        await self._changed.wait()
                    else:
                        remaining = deadline - asyncio.get_running_loop().time()
                        if remaining <= 0:
                            raise asyncio.TimeoutError
                        await asyncio.wait_for(self._changed.wait(), remaining)
                except asyncio.TimeoutError as exc:
                    raise EncoderBusy("Encoder admission timeout") from exc
            if self._closed:
                raise EncoderBusy("Encoder closed")
            task = asyncio.create_task(asyncio.to_thread(self._infer, texts))
            self._active = task
            task.add_done_callback(self._finished)
        finally:
            if foreground:
                self._foreground -= 1
                self._changed.set()
        return await asyncio.shield(task)

    async def close(self):
        """Reject waiters and drain native work before model/DB teardown."""
        self._closed = True
        self._changed.set()
        if self._active is not None:
            await asyncio.gather(asyncio.shield(self._active), return_exceptions=True)
