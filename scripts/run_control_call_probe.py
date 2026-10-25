"""Probe frozen intent/grade controls with actual local model request/response capture."""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from types import SimpleNamespace

from scripts.acceptance_runtime import ROOT, configure, runtime_environment
from scripts.control_call_options import policy_environment


def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    environment = runtime_environment(
        root,
        args.model,
        str(ROOT / "models/local_models/bge-m3"),
        str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3"),
    )
    environment["LLM_TEMPERATURE"] = "0"
    os.environ.clear()
    os.environ.update(environment)
    configure(root)

    import httpx
    from langchain_openai import ChatOpenAI

    from agent.skills.grade.skill import GradeSkill
    from core.intent.classifier import IntentClassifier, IntentClassifierConfig

    controls = json.loads(args.controls.read_text())
    report = {
        "model": args.model,
        "temperature": 0,
        "rows": [],
        "limits": [
            "single-pass task controls, not an end-to-end performance claim",
            "provider cache uncontrolled; variant order rotates by case",
        ],
    }
    attempts = []

    def capture(response):
        response.read()
        attempts.append(
            {
                "payload": json.loads(response.request.content),
                "status": response.status_code,
                "response": response.json(),
            }
        )

    with httpx.Client(timeout=180, trust_env=False) as warm_client:
        warm = warm_client.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": args.model,
                "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
                "stream": False,
                "options": {"temperature": 0, "num_predict": 16},
            },
        )
        warm.raise_for_status()
        report["warmup"] = {
            key: value
            for key, value in warm.json().items()
            if key.endswith("duration") or key.endswith("count")
        }
    with httpx.Client(event_hooks={"response": [capture]}, trust_env=False) as client:
        llm = ChatOpenAI(
            model=args.model,
            temperature=0,
            max_tokens=4096,
            timeout=60,
            max_retries=1,
            base_url="http://127.0.0.1:11434/v1",
            api_key="ollama",
            http_client=client,
        )
        for kind in ("intent", "grade"):
            variants = ["A", "P", "C", "T"] if kind == "intent" else ["A", "C", "T"]
            for index, case in enumerate(controls[kind]):
                shift = index % len(variants)
                for variant in variants[shift:] + variants[:shift]:
                    os.environ.update(
                        policy_environment(
                            SimpleNamespace(
                                query_planning=variant == "P",
                                control_no_think=variant == "C",
                                token_limit_compat=variant == "T",
                            )
                        )
                    )
                    attempts.clear()
                    started = time.perf_counter()
                    row = {"kind": kind, "id": case["id"], "variant": variant}
                    try:
                        if kind == "intent":
                            result = IntentClassifier(
                                llm, IntentClassifierConfig(max_retries=0)
                            ).classify(case["query"])
                            row["output"] = result.model_dump() | {"force_rag": result.force_rag}
                            row["rule_pass"] = (
                                not result.force_rag
                                and (
                                    not case.get("intent") or result.intent.value == case["intent"]
                                )
                                and (
                                    variant != "P"
                                    or result.retrieval_only is case["retrieval_only"]
                                )
                            )
                        else:
                            result = GradeSkill(llm=llm).chain.invoke(
                                {"question": case["query"], "context": case["context"]}
                            )
                            row["output"] = result
                            row["rule_pass"] = (
                                GradeSkill._parse_relevance(result) is case["expected"]
                            )
                    except Exception as exc:
                        row.update(error=type(exc).__name__, rule_pass=None)
                    row.update(
                        latency_ms=(time.perf_counter() - started) * 1000,
                        physical_attempts=list(attempts),
                    )
                    report["rows"].append(row)
                    (root / "report.json").write_text(
                        json.dumps(report, ensure_ascii=False, indent=2)
                    )
                    print(
                        f"{kind}/{case['id']} {variant}: {row['latency_ms'] / 1000:.2f}s pass={row['rule_pass']}",
                        flush=True,
                    )
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--controls",
        type=Path,
        default=ROOT / "docs/specs/control-call-cost/validation/task-controls.json",
    )
    parser.add_argument("--model", default="qwen3:14b")
    raise SystemExit(run(parser.parse_args()))
