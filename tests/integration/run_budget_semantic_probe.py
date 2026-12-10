"""Bounded actual tool roundtrip and longer-answer budget compatibility probe."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def run(args):
    from scripts.acceptance_runtime import configure

    cases = json.loads(
        (
            ROOT / "docs/specs/rag-readiness-foundations/validation/prompt-development.json"
        ).read_text()
    )["cases"]
    case = next(c for c in cases if c["id"] == "multi_claim")
    configure(args.output)
    import httpx
    from langchain_core.documents import Document
    from langchain_core.messages import HumanMessage, ToolMessage

    from agent.mcp.tools_registry import UtilityToolsServer
    from core.fast_mode import _format_context, _stream_prompt
    from models.llm_models import create_custom_llm

    attempts = []
    original = httpx.Client.send

    def send(client, request, *positional, **kwargs):
        if request.url.host != "127.0.0.1" or request.url.path != "/v1/chat/completions":
            return original(client, request, *positional, **kwargs)
        row = {"payload": json.loads(request.content), "status": None}
        attempts.append(row)
        started = time.perf_counter()
        try:
            response = original(client, request, *positional, **kwargs)
            response.read()
            row.update(status=response.status_code, response=response.json())
            return response
        except Exception as exc:
            row["error"] = type(exc).__name__
            raise
        finally:
            row["elapsed_ms"] = (time.perf_counter() - started) * 1000
            with (args.output / "attempts.jsonl").open("a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    httpx.Client.send = send
    llm = create_custom_llm(
        model_name="qwen3.5:9b", temperature=0, max_tokens=4096, timeout=60, max_retries=1
    )
    with httpx.Client(timeout=180, trust_env=False) as client:
        warm = client.post(
            "http://127.0.0.1:11434/api/chat",
            json={
                "model": "qwen3.5:9b",
                "messages": [{"role": "user", "content": "只回复OK。/no_think"}],
                "stream": False,
                "options": {"temperature": 0, "num_predict": 16},
            },
        )
        warm.raise_for_status()
        (args.output / "warmup.json").write_text(json.dumps(warm.json(), ensure_ascii=False))
    rows = []
    for name in ("calculator_roundtrip", "long_eight_parameters"):
        before = len(attempts)
        started = time.perf_counter()
        row = {"arm": args.arm, "case_id": name, "error": None}
        try:
            if name == "calculator_roundtrip":
                tools = [
                    {
                        "type": "function",
                        "function": {
                            "name": "calculator",
                            "description": "计算数学表达式并返回结果。",
                            "parameters": {
                                "type": "object",
                                "properties": {"expression": {"type": "string"}},
                                "required": ["expression"],
                            },
                        },
                    }
                ]
                messages = [
                    HumanMessage(content="请调用calculator计算128乘以37，并报告工具返回的结果。")
                ]
                call = llm.bind_tools(tools).invoke(messages)
                row["tool_calls"] = call.tool_calls
                if len(call.tool_calls) != 1 or call.tool_calls[0]["name"] != "calculator":
                    row["error"] = "expected_calculator_call_missing"
                else:
                    request = call.tool_calls[0]
                    result = UtilityToolsServer.calculate(**request["args"])
                    row["tool_result"] = result
                    row["answer"] = llm.invoke(
                        messages + [call, ToolMessage(content=result, tool_call_id=request["id"])]
                    ).content
                    row["rule_pass"] = "4736" in result and "4736" in row["answer"]
            else:
                docs = [
                    Document(page_content=d["content"], metadata={"source": d["source"]})
                    for d in case["evidence"]
                ]
                row["manual_required"] = case["manual_required"]
                row["evidence"] = case["evidence"]
                row["answer"] = llm.invoke(
                    _stream_prompt.format_messages(
                        question=case["query"], context=_format_context(docs)
                    )
                ).content
        except Exception as exc:
            row["error"] = type(exc).__name__
        row.update(
            latency_ms=(time.perf_counter() - started) * 1000, physical_attempts=attempts[before:]
        )
        rows.append(row)
        (args.output / "results.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
        print(args.arm, name, row["error"], len(attempts) - before, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", choices=["A", "T"], required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", action="store_true")
    args = parser.parse_args()
    args.output = args.output.resolve()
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
        env.update(policy_environment(SimpleNamespace(token_limit_compat=args.arm == "T")))
        env["LLM_TEMPERATURE"] = "0"
        raise SystemExit(
            subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--worker"],
                env=env,
                cwd=ROOT,
            ).returncode
        )
