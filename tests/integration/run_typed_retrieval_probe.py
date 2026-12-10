"""Temporary real document-ingestion and typed retrieval diagnostic."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def run(args):
    from scripts.acceptance_runtime import configure

    protocol = json.loads(args.protocol.read_text())
    configure(args.output)
    from fastapi.testclient import TestClient

    from api.main import app
    from core.retrieval.hybrid_retriever import get_hybrid_retriever
    from core.retrieval.workflow import get_retrieval_workflow

    corpus = {d["source"]: d["content"] for c in protocol["cases"] for d in c["evidence"]}
    calls = []
    with TestClient(app) as client:
        for name, content in corpus.items():
            response = client.post(
                "/api/documents/upload", files={"file": (name, content.encode(), "text/plain")}
            )
            response.raise_for_status()
            detail = client.get("/api/documents/" + response.json()["id"])
            detail.raise_for_status()
            if detail.json()["status"] != "indexed":
                raise RuntimeError("fixture indexing failed")
        retriever = get_hybrid_retriever()
        original = retriever.retrieve_with_info

        def observed(query, *positional, **kwargs):
            result = original(query, *positional, **kwargs)
            calls.append(
                {
                    "query": query,
                    "top_k": kwargs.get("top_k"),
                    "documents": [
                        {"content": d.page_content, "metadata": d.metadata}
                        for d in result.documents
                    ],
                }
            )
            return result

        retriever.retrieve_with_info = observed
        workflow = get_retrieval_workflow()
        for case in protocol["cases"][:18]:
            before = len(calls)
            result = workflow.retrieve(case["query"], final_k=3, include_corrections=False)
            row = {
                "case_id": case["id"],
                "query": case["query"],
                "diagnostics": result.diagnostics,
                "should_generate": result.should_generate,
                "retrievals": calls[before:],
                "documents": [
                    {"content": d.page_content, "metadata": d.metadata} for d in result.documents
                ],
            }
            with (args.output / "retrievals.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
            print(case["id"], result.should_generate, len(calls) - before, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--typed", action="store_true")
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.protocol = args.protocol.resolve()
    if args.worker:
        run(args)
    else:
        from types import SimpleNamespace

        from scripts.acceptance_runtime import runtime_environment
        from scripts.control_call_options import policy_environment

        args.output.mkdir(parents=True, exist_ok=False)
        env = runtime_environment(
            args.output,
            "qwen3.5:9b",
            str(ROOT / "models/local_models/bge-m3"),
            str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3"),
        )
        env.update(policy_environment(SimpleNamespace(typed_comparison=args.typed)))
        env.update({"RETRIEVAL_CANDIDATE_FUNNEL_ENABLED": "false", "LLM_TEMPERATURE": "0"})
        raise SystemExit(
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--worker"],
                env=env,
                cwd=ROOT,
            ).returncode
        )
