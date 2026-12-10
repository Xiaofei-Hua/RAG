"""Compare two local BM25 implementations on the same publication database."""

import argparse
import importlib.util
import json
import sys
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from langchain_core.documents import Document

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from core.retrieval.bm25_retriever import BM25Retriever
from scripts.load_test import percentile


def original(path):
    spec = importlib.util.spec_from_file_location(
        "baseline_bm25", path / "core/retrieval/bm25_retriever.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.BM25Retriever


def measured_build(implementation, documents):
    index = implementation()
    index._tokenize("warm tokenizer")
    tracemalloc.start()
    started = perf_counter()
    index.add_documents(documents)
    build_seconds = perf_counter() - started
    retained, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return index, {
        "seconds_under_tracemalloc": build_seconds,
        "allocated_bytes": retained,
        "peak_bytes": peak,
    }


def compare(implementations, documents, query_groups, extras):
    indexes, result = {}, {"build": {}, "queries": {}, "append_ms": {}}
    for name, implementation in implementations.items():
        indexes[name], result["build"][name] = measured_build(implementation, documents)
    for group, queries in query_groups.items():
        elapsed = {name: [] for name in indexes}
        for repeat in range(5):
            for question in queries:
                answers = []
                for name in list(indexes)[:: -1 if repeat % 2 else 1]:
                    start = perf_counter()
                    hits = indexes[name].retrieve(question, top_k=5)
                    elapsed[name].append((perf_counter() - start) * 1000)
                    answers.append([(r.document.metadata["source"], r.rank, r.score) for r in hits])
                assert answers[0] == answers[1], question
        result["queries"][group] = {
            name: {
                "n": len(times),
                "p50_ms": percentile(times, 0.5),
                "p95_ms": percentile(times, 0.95),
            }
            for name, times in elapsed.items()
        }
    for name, index in indexes.items():
        result["append_ms"][name] = {}
        for count in (1, 64):
            start = perf_counter()
            index.add_documents(extras[:count])
            result["append_ms"][name][count] = (perf_counter() - start) * 1000
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = json.loads((ROOT / "data/benchmark/public_qa/bundle.json").read_text(encoding="utf-8"))
    public = [
        Document(page_content=v["text"], metadata={"source": k})
        for k, v in data["documents"].items()
    ]
    generated = [
        Document(
            page_content=f"Product series tolerance rating batch code sku{i:06d}",
            metadata={"source": f"item{i}.txt"},
        )
        for i in range(4096)
    ]
    variants = {"baseline": original(args.baseline), "candidate": BM25Retriever}
    with TemporaryDirectory() as tmp:
        import documents.document_registry as registry

        registry.DEFAULT_DB_PATH = str(Path(tmp) / "publication.db")
        report = {
            "public_280": compare(
                variants, public, {"questions": [c["query"] for c in data["cases"]]}, generated
            ),
            "synthetic_4096": compare(
                variants,
                generated,
                {
                    "rare": ["sku000000", "sku000009", "sku002047", "sku004095"],
                    "common": ["series", "batch tolerance"],
                    "absent": ["notindexed"],
                },
                public,
            ),
        }
        registry.reset_document_registry()
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
