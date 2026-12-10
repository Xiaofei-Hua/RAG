"""Run the production benchmark and count local MMR batches without recording their text."""

import hashlib
import json
import math
import os
import statistics
import time
from collections import Counter
from contextvars import ContextVar
from unittest.mock import patch

from models.bge_m3_embeddings import BGEM3Embeddings
from scripts import run_benchmark


def measure():
    paired = os.getenv("RAG_MMR_PAIRED") == "1"
    force_misses = os.getenv("RAG_MMR_FORCE_MISSES") == "1"
    counts = Counter()
    rankings = {}
    samples = {"on": [], "off": []}
    retrieve = run_benchmark._retrieve

    async def alternating(query, **kwargs):
        # 首轮逐题预热，后续轮次按 ABBA 切换。原基准在每轮入口清空上层结果缓存。
        round_index = counts[query]
        counts[query] += 1
        enabled = round_index % 4 in (2, 3) or round_index == 0
        os.environ["RETRIEVAL_MMR_BATCH_CACHE_ENABLED"] = "true" if enabled else "false"
        start = time.perf_counter()
        docs, info = await retrieve(query, **kwargs)
        elapsed = (time.perf_counter() - start) * 1000
        ranked = [doc["chunk_id"] for doc in docs]
        assert rankings.setdefault(query, ranked) == ranked
        if round_index:
            samples["on" if enabled else "off"].append(elapsed)
        return docs, info

    active = ContextVar("measuring_mmr", default=False)
    requests, forwards = [], []
    batches = set()
    original = BGEM3Embeddings.embed_mmr_batch
    encode = BGEM3Embeddings._encode

    def counted(self, texts, **kwargs):
        if active.get():
            forwards.append(len(texts))
        return encode(self, texts, **kwargs)

    def batch(self, texts):
        identity = tuple(hashlib.sha256(t.encode()).digest() for t in texts)
        batches.add(identity)
        if force_misses:
            self._mmr_batches.clear()
        token = active.set(True)
        start = time.perf_counter()
        try:
            return original(self, texts)
        finally:
            requests.append((time.perf_counter() - start) * 1000)
            active.reset(token)

    with (
        patch.object(BGEM3Embeddings, "embed_mmr_batch", batch),
        patch.object(BGEM3Embeddings, "_encode", counted),
    ):
        if paired:
            with patch.dict(os.environ), patch.object(run_benchmark, "_retrieve", alternating):
                result = run_benchmark.main()
        else:
            result = run_benchmark.main()
    if paired:
        for arm, values in samples.items():
            assert values, "use --repeats 5 or more for a paired run"
            print(
                "MMR_PAIRED",
                arm,
                json.dumps(
                    {
                        "n": len(values),
                        "p50_ms": statistics.median(values),
                        "p95_ms": sorted(values)[math.ceil(len(values) * 0.95) - 1],
                        "qps": len(values) * 1000 / sum(values),
                    }
                ),
            )
    metrics = {
        "batches": len(requests),
        "distinct_batches": len(batches),
        "document_forwards": len(forwards),
        "documents_encoded": sum(forwards),
        "mmr_encoding_p50_ms": statistics.median(requests) if requests else None,
    }
    print("MMR_PROFILE", json.dumps(metrics))
    return result


if __name__ == "__main__":
    raise SystemExit(measure())
