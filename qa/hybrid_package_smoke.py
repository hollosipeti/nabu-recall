"""Offline native-container smoke test. Never run against a real /data volume."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen

from embedding_cache import EmbeddingCache
from encoder_arbiter import EncoderArbiter
from hybrid_search_onnx import local_onnx_encoder
from hybrid_retrieval import Retrieval
from hybrid_search_vectorized import VectorizedHybridIndex
from store import Store


def check_bridge(mode="legacy"):
    data = Path("/data")
    if not data.is_dir() or any(data.iterdir()):
        raise RuntimeError("Packaging smoke requires an empty disposable /data")
    (data/"options.json").write_text(json.dumps({
        "openai_api_key":"","bridge_token":"synthetic-smoke",
        "dashboard_password":"synthetic-only","recall_search_mode":mode
    }), encoding="utf-8")
    if mode in ("shadow","hybrid"):
        seeded=Store(data/"recall.sqlite3")
        try:
            seeded.apply([{"action":"add","fact":"A csomagolási tesztláda a kamrában van."}])
        finally:
            seeded.db.close()
    process = subprocess.Popen(["/run.sh"])
    try:
        deadline = time.monotonic()+30
        result = None
        while time.monotonic()<deadline:
            if process.poll() is not None:
                raise RuntimeError("APP exited during startup")
            try:
                request = Request("http://127.0.0.1:8765/bridge/ping",
                                  data=b"{}",headers={"X-Recall-Token":"synthetic-smoke",
                                  "Content-Type":"application/json"})
                with urlopen(request,timeout=1) as response:
                    result = json.load(response)
                break
            except OSError:
                time.sleep(.1)
        if not result or result.get("ok") is not True or result.get("ai_ready") is not False:
            raise RuntimeError("Unexpected bridge ping")
        request = Request("http://127.0.0.1:8765/bridge/recall",
                          data=b'{"query":"synthetic"}',
                          headers={"X-Recall-Token":"synthetic-smoke","Content-Type":"application/json"})
        with urlopen(request,timeout=3) as response:
            assert json.load(response)=={"context":"","ai_ready":False}
        assert (data/"recall.sqlite3").read_bytes()[:16] != b"SQLite format 3\x00"
        assert (data/"recall.key").is_file()
        assert result["version"]=="4.1.0-alpha.2"
        if mode in ("shadow","hybrid"):
            reader=Store(data/"recall.sqlite3")
            try:
                deadline=time.monotonic()+30
                indexed=False
                while time.monotonic()<deadline:
                    if process.poll() is not None:
                        raise RuntimeError("APP stopped during shadow startup")
                    table=reader.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='experimental_embedding_cache_v1'").fetchone()
                    if table:
                        count=reader.db.execute("SELECT count(*) FROM experimental_embedding_cache_v1 WHERE dimension=384").fetchone()[0]
                        if count==1:
                            indexed=True
                            break
                    time.sleep(.1)
                assert indexed,"APP shadow worker did not populate cache"
                assert reader.memory_list()[0]["fact"]=="A csomagolási tesztláda a kamrában van."
                print("PACKAGED_SHADOW_INDEX_OK",flush=True)
            finally:
                reader.db.close()
        print("PACKAGED_BRIDGE_OK",json.dumps({"mode":mode,**result}),flush=True)
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise RuntimeError("APP shutdown timed out")
    assert process.returncode==0, process.returncode


async def check_hybrid():
    assert importlib.util.find_spec("torch") is None
    import numpy as np
    import onnxruntime as ort
    encode = local_onnx_encoder("/opt/e5",backend="onnx-fp32")
    vectors = np.asarray(encode(["query: Hol van a kék doboz?",
                                 "passage: A kék doboz a kamrában van."]))
    assert vectors.shape==(2,384) and np.isfinite(vectors).all()
    assert np.allclose(np.linalg.norm(vectors,axis=1),1,atol=1e-5)
    arbiter=EncoderArbiter(encode)
    with tempfile.TemporaryDirectory() as tmp:
        store=Store(Path(tmp)/"synthetic.sqlite3")
        try:
            cache=EmbeddingCache(store,"package-smoke-fp32",384)
            store.apply([{"action":"add","fact":"A kék doboz a kamrában van."}])
            snap=cache.pending()[0]
            vector=(await arbiter.infer(["passage: "+snap.text]))[0]
            assert cache.put(snap,vector)
            calls=[]
            async def legacy(query):
                calls.append(1)
                return [],[]
            retrieval=Retrieval(cache,arbiter,legacy,timeout=10,
                                index_factory=VectorizedHybridIndex)
            result=await retrieval.retrieve("Hol van a kék doboz?",eligible=True)
            assert result.path=="hybrid" and result.memories[0]["id"]==snap.id
            store.remove_memory(snap.id)
            assert (await retrieval.retrieve("Hol van a kék doboz?",eligible=True)).path=="legacy"
            assert len(calls)==1
        finally:
            await arbiter.close()
            store.db.close()
    print("PACKAGED_FP32_OK",json.dumps({"machine":platform.machine(),
                                        "onnxruntime":ort.__version__,
                                        "numpy":np.__version__,
                                        "dimension":384}),flush=True)


if __name__=="__main__":
    check_bridge(os.environ.get("SMOKE_MODE","legacy"))
    asyncio.run(check_hybrid())
