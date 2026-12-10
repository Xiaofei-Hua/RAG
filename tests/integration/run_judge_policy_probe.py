"""Frozen real-model NLI policy probe with complete physical request capture."""

import argparse
import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


ENDPOINT = "http://127.0.0.1:11434/v1"


def runtime_for_arm(output, arm):
    from scripts.acceptance_runtime import runtime_environment

    env = runtime_environment(
        output,
        "qwen3.5:9b",
        str(ROOT / "models/local_models/bge-m3"),
        str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3"),
    )
    env.update(policy_for_arm(arm))
    env["LLM_TEMPERATURE"] = "0"
    return env


def policy_for_arm(arm):
    from types import SimpleNamespace

    from scripts.control_call_options import policy_environment

    return policy_environment(
        SimpleNamespace(
            token_limit_compat=arm in {"T", "TJ"},
            judge_token_limit_compat=arm in {"S0", "S1", "P0", "P1", "P3", "M0", "M1", "I1", "I4"},
            judge_no_think=arm in {"TJ", "S0", "S1", "P0", "P1", "P3", "M0", "M1", "I1", "I4"},
            grounding_source_context=arm in {"S1", "P0", "P1", "P3", "M0", "M1", "I1", "I4"},
            judge_single_contract=arm in {"P1", "P3", "M0", "M1", "I1", "I4"},
            grounding_source_mapping=arm in {"M1", "I1", "I4"},
        )
    )


def configure_instruction_for_arm(arm):
    if arm in {"P1", "P3", "M0", "M1", "I1"}:
        from core.prompts.domain_profile import get_active_profile

        get_active_profile().prompts["entail_single"] = (
            (ROOT / "docs/specs/grounding-entail-contract/validation/entail-single-p1.txt")
            .read_text()
            .rstrip("\n")
        )
        if arm == "P3":
            protocol = json.loads(
                (
                    ROOT / "docs/specs/grounding-entail-contract/validation/nli-protocol-p3-v1.json"
                ).read_text()
            )
            get_active_profile().prompts["entail_single"] = protocol["request_contract"][
                "candidate_instruction"
            ]


def raw_format_observation(text):
    if text is None:
        return {
            "raw_json_parse_status": "missing",
            "strict_schema_valid": None,
            "raw_format_failure_reason": "missing content",
        }
    try:
        value = json.loads(text)
    except (TypeError, ValueError) as exc:
        return {
            "raw_json_parse_status": "decode_error",
            "strict_schema_valid": None,
            "raw_format_failure_reason": type(exc).__name__,
        }
    valid = (
        type(value) is dict
        and set(value) == {"supported", "rationale"}
        and type(value["supported"]) is bool
        and type(value["rationale"]) is str
    )
    return {
        "raw_json_parse_status": "parsed",
        "strict_schema_valid": valid,
        "raw_format_failure_reason": None if valid else "schema mismatch",
    }


def raw_verdict_schema(text):
    return raw_format_observation(text)["strict_schema_valid"]


async def run(args):
    from scripts.acceptance_runtime import configure

    protocol = json.loads(args.protocol.read_text())
    configure(args.output, local_required=True)
    configure_instruction_for_arm(args.arm)
    if args.arm in {"I1", "I4"}:
        from core.prompts.domain_profile import get_active_profile

        key = "baseline_instruction" if args.arm == "I1" else "candidate_instruction"
        assert get_active_profile().prompts["entail_single"] == protocol["request_contract"][key]
    import httpx

    from agent.eval.judge import LLMJudge

    attempts = []
    original = httpx.AsyncClient.send
    active_case = None

    async def send(client, request, *positional, **kwargs):
        if request.url.path != "/v1/chat/completions":
            return await original(client, request, *positional, **kwargs)
        assert str(request.url) == ENDPOINT + "/chat/completions"
        row = {
            "case_id": active_case,
            "payload": json.loads(request.content),
            "status": None,
            "endpoint": str(request.url),
        }
        attempts.append(row)
        started = time.perf_counter()
        try:
            response = await original(client, request, *positional, **kwargs)
            await response.aread()
            row.update(status=response.status_code, response=response.json())
            return response
        except Exception as exc:
            row["error"] = type(exc).__name__
            raise
        finally:
            row["elapsed_ms"] = (time.perf_counter() - started) * 1000
            with (args.output / "model-attempts.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    httpx.AsyncClient.send = send
    judge = LLMJudge(cache_path=str(args.output / "judge.sqlite3"))
    assert judge._model_config.base_url == ENDPOINT
    judge._get_llm()
    try:
        for case in protocol["cases"]:
            active_case = case["id"]
            before = len(attempts)
            started = time.perf_counter()
            if "kept_evidence" in case:
                from agent.skills.generate.skill import GenerateSkill

                contexts = GenerateSkill._grounding_contexts(
                    {"contexts": case["contexts"], "evidence": case["kept_evidence"]}
                )
                context_blob = "\n\n".join(
                    f"[片段{i + 1}] {c.strip()}" for i, c in enumerate(contexts) if c.strip()
                )
            else:
                context_blob = case["context_blob"]
            verdict = None
            mapping_elapsed = None
            if args.arm in {"M1", "I1", "I4"}:
                from agent.guardrails.source_mapping import source_mapping_verdict

                mapping_started = time.perf_counter()
                verdict = source_mapping_verdict(case["claim"], case.get("kept_evidence"))
                mapping_elapsed = (time.perf_counter() - mapping_started) * 1000
            method = "deterministic_source_mapping" if verdict is not None else "llm"
            if verdict is None:
                verdict = await judge.aentail(case["claim"], context_blob)
            elapsed = (time.perf_counter() - started) * 1000
            result = verdict.supported if verdict is not None else None
            actual = attempts[before:]
            response = actual[-1].get("response", {}) if actual else {}
            choices = response.get("choices", [])
            raw_content = choices[0].get("message", {}).get("content") if choices else None
            row = {
                "arm": args.arm,
                "method": method,
                "mapping_elapsed_ms": mapping_elapsed,
                "raw_schema_valid": raw_verdict_schema(raw_content),
                **(
                    raw_format_observation(raw_content)
                    if method == "llm"
                    else {
                        "raw_json_parse_status": "not_applicable",
                        "strict_schema_valid": None,
                        "raw_format_failure_reason": None,
                    }
                ),
                "case_id": active_case,
                "claim": case["claim"],
                "context_blob": context_blob,
                "expected_supported": case["expected_supported"],
                "supported": result,
                "correct": (result is case["expected_supported"])
                if case.get("factual_claim", True)
                else None,
                "factual_claim": case.get("factual_claim", True),
                "rationale": verdict.rationale if verdict else None,
                "latency_ms": elapsed if len(attempts) > before else None,
                "observed_elapsed_ms": elapsed,
                "physical_calls": len(attempts) - before,
                "judge_available": judge.available,
                "physical_attempts": attempts[before:],
            }
            with (args.output / "verdicts.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(args.arm, active_case, result, round(elapsed), "ms", flush=True)
    finally:
        judge.close()
        httpx.AsyncClient.send = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--arm",
        choices=["T", "TJ", "S0", "S1", "P0", "P1", "P3", "M0", "M1", "I1", "I4"],
        required=True,
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    args.output, args.protocol = args.output.resolve(), args.protocol.resolve()
    if args.worker:
        asyncio.run(run(args))
    else:
        args.output.mkdir(parents=True, exist_ok=False)
        env = runtime_for_arm(args.output, args.arm)
        raise SystemExit(
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--worker"],
                env=env,
                cwd=ROOT,
            ).returncode
        )
