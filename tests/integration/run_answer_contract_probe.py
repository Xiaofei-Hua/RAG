"""Temporary frozen complete-evidence probe, archived with experiment results."""

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def paired_mode_cost(baseline, candidate):
    """Require all paired observations before judging a mode cost."""
    from statistics import median

    if (
        len(baseline) != 3
        or len(candidate) != 3
        or any(value is None for value in baseline + candidate)
    ):
        return {"ratio": None, "decision": "indeterminate"}
    if median(baseline) <= 0:
        return {"ratio": None, "decision": "indeterminate"}
    ratio = median(candidate) / median(baseline)
    return {"ratio": ratio, "decision": "reject" if ratio > 2 else "within_pilot_budget"}


async def run(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    protocol = json.loads(args.protocol.read_text())
    os.environ.update(
        {
            "PYTHON_DOTENV_DISABLED": "1",
            "DOMAIN_PROFILE": "general",
            "FAST_LLM_NO_THINK_ENABLED": str(args.arm != "E3T").lower(),
            "FAST_CITATION_PROMPT_ENABLED": "true",
            "FAST_ANSWER_CONTRACT_ENABLED": str(args.arm in {"C", "CR"}).lower(),
            "FAST_QUERY_REREAD_ENABLED": str(
                args.arm in {"R", "CR", "E", "E1", "E2", "E3", "E3T", "E4", "E5"}
            ).lower(),
            "FAST_EVIDENCE_LED_ANSWER_ENABLED": str(
                args.arm in {"E", "E1", "E2", "E3", "E3T", "E4", "E5"}
            ).lower(),
            "FAST_NUMERIC_COMPARISON_ENABLED": str(args.arm in {"E4", "E5"}).lower(),
            "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED": "false",
            "JUDGE_TOKEN_LIMIT_COMPAT_ENABLED": "false",
            "JUDGE_LLM_NO_THINK_ENABLED": "false",
            "CONTROL_LLM_NO_THINK_ENABLED": "false",
            "RETRIEVAL_TYPED_COMPARISON_ENABLED": "true",
        }
    )
    import httpx
    from langchain_core.documents import Document
    from langchain_openai import ChatOpenAI
    from qa_transport_probe import install_response_capture

    from core.fast_mode import _finalize_answer, _format_context, _get_prompt, _prompt_values
    from core.prompts.domain_profile import get_active_profile
    from models.llm_models import bind_task_policy
    from utils.think_tag_utils import strip_think_tags

    if args.arm in {"E1", "E2", "E3", "E3T", "E4", "E5"}:
        version = {"E1": "v1", "E2": "v2"}.get(args.arm, "v3")
        get_active_profile().prompts["fast_evidence_led_rules"] = (
            (
                ROOT
                / "docs/specs/rag-evidence-led-answer/validation"
                / f"evidence-rules-{version}.txt"
            )
            .read_text()
            .rstrip("\n")
        )
    if args.arm == "E4":
        from core.retrieval import numeric_comparison as numeric_module

        original_numeric = numeric_module.numeric_comparison

        def frozen_numeric(*values, **options):
            result = original_numeric(*values, **options)
            if result is not None:
                result = dict(result)
                result.pop("record_value_relation", None)
            return result

        numeric_module.numeric_comparison = frozen_numeric
        get_active_profile().prompts["fast_numeric_comparison_rules"] = (
            (ROOT / "docs/specs/grounded-numeric-comparison/validation/numeric-rules-v1.txt")
            .read_text()
            .rstrip("\n")
        )
    install_response_capture(root / "model-responses.jsonl")
    install_response_capture(root / "warmup-observations.jsonl", native_warmup=True)
    attempts = []

    async def capture(request):
        if request.url.path == "/v1/chat/completions":
            row = {
                "case_id": case_id,
                "payload": json.loads(request.content),
                "endpoint": str(request.url),
            }
            attempts.append(row)
            with (root / "model-inputs.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    async with httpx.AsyncClient(
        timeout=180, trust_env=False, event_hooks={"request": [capture]}
    ) as client:
        case_id = "warmup"
        if protocol.get("warmup_calls", 1):
            try:
                warm = await client.post(
                    "http://127.0.0.1:11434/api/chat",
                    json={
                        "model": "qwen3.5:9b",
                        "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
                        "stream": False,
                        "options": {"temperature": 0, "num_predict": 16},
                    },
                )
                (root / "warmup.json").write_text(json.dumps(warm.json(), ensure_ascii=False))
                warm.raise_for_status()
            except Exception as exc:
                failure = {"error": type(exc).__name__, "planned_cases": len(protocol["cases"])}
                (root / "preparation-failure.json").write_text(json.dumps(failure))
                with (root / "answers.jsonl").open("w") as output:
                    for case in protocol["cases"]:
                        row = {
                            "arm": args.arm,
                            "case_id": case["id"],
                            "status": "unexecuted_preparation_failure",
                            "first_checked_body_ms": None,
                            "first_model_token_ms": None,
                            "elapsed_ms": None,
                            "answer": None,
                            "usage": None,
                            "physical_calls": 0,
                            "error": type(exc).__name__,
                        }
                        output.write(json.dumps(row, ensure_ascii=False) + "\n")
                raise
        llm = ChatOpenAI(
            model="qwen3.5:9b",
            temperature=0,
            max_tokens=4096,
            max_retries=1,
            timeout=60,
            base_url="http://127.0.0.1:11434/v1",
            api_key="ollama",
            http_async_client=client,
        )
        prompt, _ = _get_prompt(llm)
        chain = prompt | bind_task_policy(llm, "fast", source=llm)
        for case in protocol["cases"]:
            case_id = case["id"]
            docs = [
                Document(page_content=d["content"], metadata={"source": d["source"]})
                for d in case["evidence"]
            ]
            started = time.perf_counter()
            first_token, usage, error = None, None, None
            chunks, verdict, checked = [], None, None
            before = len(attempts)
            try:
                async with asyncio.timeout(190):
                    async for chunk in chain.astream(
                        _prompt_values(
                            case["query"],
                            case.get("formatted_context") or _format_context(docs),
                            docs,
                        )
                    ):
                        chunks.append(chunk.content)
                        if chunk.content and first_token is None:
                            first_token = (time.perf_counter() - started) * 1000
                        usage = chunk.usage_metadata or usage
                    raw = strip_think_tags("".join(chunks))
                    if raw:
                        verdict = _finalize_answer(raw, docs)
                        checked = (time.perf_counter() - started) * 1000
            except Exception as exc:
                error = type(exc).__name__
            elapsed = (time.perf_counter() - started) * 1000
            row = {
                "contract_revision": protocol.get("contract_revision", 1),
                "arm": args.arm,
                "case_id": case_id,
                "query": case["query"],
                "manual_required": case["manual_required"],
                "evidence": case["evidence"],
                "first_checked_body_ms": checked,
                "first_model_token_ms": first_token,
                "elapsed_ms": elapsed,
                "raw_answer": "".join(chunks),
                "answer": verdict.sanitized_content if verdict else None,
                "validation": verdict.metadata if verdict else None,
                "usage": usage,
                "physical_calls": len(attempts) - before,
                "error": error,
                "scope": protocol.get(
                    "scope",
                    "fixed complete evidence; excludes retrieval and publication availability",
                ),
            }
            with (root / "answers.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(args.arm, case_id, round(elapsed), "done" if verdict else "failed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--arm",
        choices=["F", "C", "R", "CR", "E", "E1", "E2", "E3", "E3T", "E4", "E5"],
        required=True,
    )
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(run(parser.parse_args()))
