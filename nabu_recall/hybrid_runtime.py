"""Opt-in APP shadow and guarded active hybrid lifecycle.

The model dependencies are optional in the legacy image. Import only after
explicit enablement. No payload logging, new AI calls or external downloads.
"""
import asyncio
from collections import Counter
import logging
from pathlib import Path
from time import perf_counter

LOG = logging.getLogger("nabu_recall")
MODEL_KEY = "multilingual-e5-small:fd1525a9fd15316a2d503bf26ab031a61d056e98:onnx-fp32:pool-v1:passage-v1"


def load_encoder(path):
    from hybrid_search_onnx import local_onnx_encoder
    return local_onnx_encoder(path,backend="onnx-fp32")


class ShadowRuntime:
    def __init__(self,store,*,mode="legacy",model_path="/opt/e5",loader=load_encoder):
        self.store=store
        self.mode=mode if mode in ("legacy","shadow","hybrid") else "legacy"
        self.model_path=Path(model_path)
        self.loader=loader
        self.status="disabled"
        self.counts=Counter()
        self._queue=asyncio.Queue(maxsize=4)
        self._task=None
        self._worker=None
        self._worker_task=None
        self._arbiter=None
        self._cache=None
        self._retrieval=None
        self._closing=False

    def start(self):
        if self.mode not in ("shadow","hybrid") or self._task is not None or self._closing:
            return
        self.status="loading"
        self._task=asyncio.create_task(self._run())

    def observe(self,query,turns,memories,selection):
        """Synchronous bounded submission, never await or change APP response."""
        if self.mode!="shadow" or self.status!="ready" or self._closing:
            return
        try:
            mids={m["id"] for m in memories}&{x for x in selection.get("memory_ids",[]) if type(x) is int}
            tids={t["id"] for t in turns}&{x for x in selection.get("turn_ids",[]) if type(x) is int}
            self._queue.put_nowait((query,mids,tids,self._cache.revision()))
            self.counts["queued"]+=1
        except asyncio.QueueFull:
            self.counts["queue_full"]+=1
            LOG.info("NR_SHADOW skipped=queue_full")
        except Exception as exc:
            self.counts["submission_error"]+=1
            LOG.warning("NR_SHADOW submission_error=%s",type(exc).__name__)

    async def active_candidates(self,query):
        """No paid fallback here: the original APP handler owns it."""
        if self.mode!="hybrid":
            return None
        if self.status!="ready" or self._closing:
            LOG.info("NR_HYBRID path=legacy reason=not_ready")
            return None
        start=perf_counter()
        try:
            result=await self._retrieval.retrieve(query,eligible=True)
            LOG.info("NR_HYBRID candidate_path=%s reason=%s candidate_ms=%.3f",
                     result.path,result.reason or "none",(perf_counter()-start)*1000)
            return result if result.path=="hybrid" else None
        except Exception as exc:
            LOG.warning("NR_HYBRID path=legacy reason=%s",type(exc).__name__)
            return None

    def is_current(self,result):
        try:
            return (self.status=="ready" and not self._closing
                    and self._retrieval.is_current(result))
        except Exception:
            return False

    async def _run(self):
        try:
            from embedding_cache import EmbeddingCache
            from embedding_worker import EmbeddingWorker
            from encoder_arbiter import EncoderArbiter
            from hybrid_retrieval import Retrieval
            from hybrid_search_vectorized import VectorizedHybridIndex
            encode=await asyncio.to_thread(self.loader,self.model_path)
            if self._closing:
                return
            self._cache=EmbeddingCache(self.store,MODEL_KEY,384)
            self._arbiter=EncoderArbiter(encode)
            async def no_paid_fallback(query):
                return [],[]
            self._retrieval=Retrieval(self._cache,self._arbiter,no_paid_fallback,
                                      limit=40,timeout=.25,index_factory=VectorizedHybridIndex)
            self._worker=EmbeddingWorker(self._cache,encode,arbiter=self._arbiter)
            self._worker_task=asyncio.create_task(self._worker.run())
            self.status="ready"
            LOG.info("NR_SHADOW status=ready mode=%s",self.mode)
            while not self._closing:
                item=await self._queue.get()
                try:
                    query,mids,tids,revision=item
                    if revision!=self._cache.revision():
                        self.counts["source_changed"]+=1
                        LOG.info("NR_SHADOW skipped=source_changed")
                        continue
                    start=perf_counter()
                    result=await self._retrieval.retrieve(query,eligible=True)
                    duration=(perf_counter()-start)*1000
                    if revision!=self._cache.revision():
                        self.counts["source_changed"]+=1
                        LOG.info("NR_SHADOW skipped=source_changed")
                        continue
                    selected=len(mids)+len(tids)
                    missing=len(mids-{m["id"] for m in result.memories})+len(tids-{t["id"] for t in result.turns})
                    self.counts[result.path]+=1
                    self.counts["positive" if selected else "empty"]+=1
                    if selected and result.path=="hybrid" and not missing:
                        self.counts["covered"]+=1
                    LOG.info("NR_SHADOW path=%s reason=%s selected=%d missing=%d candidate_ms=%.3f",
                             result.path,result.reason or "none",selected,missing,duration)
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self.counts["comparison_error"]+=1
                    LOG.warning("NR_SHADOW comparison_error=%s",type(exc).__name__)
                finally:
                    self._queue.task_done()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            self.status="unavailable"
            LOG.warning("NR_SHADOW unavailable=%s; legacy unchanged",type(exc).__name__)
        finally:
            if self._worker is not None:
                self._worker.stop()
            if self._worker_task is not None:
                await self._worker_task
            if self._arbiter is not None:
                await self._arbiter.close()
            while not self._queue.empty():
                self._queue.get_nowait()
                self._queue.task_done()

    async def close(self):
        self._closing=True
        if self._task is not None:
            # Loading a native model is not preemptible; await it before teardown.
            if self.status=="loading":
                await self._task
            else:
                self._task.cancel()
                await asyncio.gather(self._task,return_exceptions=True)
        self.status="closed"
