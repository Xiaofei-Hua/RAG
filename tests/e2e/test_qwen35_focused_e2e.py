from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_eval
from scripts.model_capacity.focused_cases import create_case


class CharacterTokenizer:
    def encode(self, value, **kwargs):
        return SimpleNamespace(ids=list(value))

    def decode(self, values):
        return "".join(values)


class Backend:
    def __init__(self, case, *, omit_usage=False, timeout=False, same_batch=False):
        self.case, self.calls = case, []
        self.omit_usage, self.timeout, self.same_batch = omit_usage, timeout, same_batch

    def get(self, path):
        return {
            "models": [
                {
                    "name": "fixture",
                    "digest": "own",
                    "context_length": 65536,
                    "size": 100,
                    "size_vram": 100,
                }
            ]
        }

    def chat(self, payload, *, trace_path=None):
        self.calls.append(payload)
        assert self.case["oracle_canary"] not in json.dumps(payload)
        trace_path.write_bytes(b"partial\n")
        trace_path.with_suffix(".samples.json").write_text(
            json.dumps(
                {
                    "samples": [{"total_mib": 16303, "used_mib": 13000}],
                    "complete": True,
                }
            )
        )
        if self.timeout:
            raise TimeoutError("controlled timeout")
        index = len(self.calls) - 1
        plan = self.case["tool_plan"]
        if self.same_batch and index == 0:
            selected = plan
        else:
            selected = plan[index : index + 1]
        message = {"role": "assistant", "content": "", "tool_calls": []}
        if selected:
            message["tool_calls"] = [
                {"function": {"name": p["name"], "arguments": p["arguments"]}} for p in selected
            ]
        else:
            message["content"] = json.dumps(self.case["expected"])
        response = {
            "model": "fixture",
            "message": message,
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 10000,
            "eval_count": 30,
            "elapsed_s": 0.01,
            "ttft_s": 0.001,
            "gpu_peak_mib": 13000,
        }
        if self.omit_usage:
            response.pop("prompt_eval_count")
        return response


@pytest.fixture
def rig(monkeypatch, client):
    assert client.get("/live").status_code == 200
    monkeypatch.setattr(
        focused_eval, "gpu_snapshot", lambda: {"total_mib": 16303, "used_mib": 13000}
    )
    monkeypatch.setattr(focused_eval, "system_snapshot", lambda: {"available_mib": 8000})
    return CharacterTokenizer()


def test_actual_executor_records_chain_and_separate_strict_answer(tmp_path, rig):
    case = create_case(rig, 8192, 101, "tool_chain")
    backend = Backend(case)
    row = focused_eval.execute_case(backend, case, rig, tmp_path / "case", "fixture", "own")
    assert row["score"] == 1 and row["tool_protocol_correct"]
    assert len(backend.calls) == 4
    assert [e["step"] for e in row["tool_events"]] == [0, 1, 2]
    assert len(list((tmp_path / "case").glob("request-*.json"))) == 4
    with pytest.raises(FileExistsError):
        focused_eval.execute_case(backend, case, rig, tmp_path / "case", "fixture", "own")


@pytest.mark.parametrize("failure", ["omit_usage", "timeout"])
def test_unavailable_retains_partial_bytes_and_stops_dispatch(tmp_path, rig, failure):
    case = create_case(rig, 8192, 101, "tool_chain")
    backend = Backend(case, **{failure: True})
    row = focused_eval.execute_case(backend, case, rig, tmp_path / "case", "fixture", "own")
    assert row["score"] is None and row["safe_to_continue"] is False
    assert len(backend.calls) == 1
    assert (tmp_path / "case/stream-0.ndjson").read_bytes() == b"partial\n"


def test_same_batch_future_predictions_never_become_a_valid_chain(tmp_path, rig):
    case = create_case(rig, 8192, 101, "tool_chain")
    row = focused_eval.execute_case(
        Backend(case, same_batch=True), case, rig, tmp_path / "case", "fixture", "own"
    )
    assert row["score"] == 0 and not row["tool_protocol_correct"]


def test_growing_tool_history_is_rejected_before_dispatch(tmp_path, rig):
    case = create_case(rig, 8192, 101, "tool_chain")
    case["tool_plan"][0]["result"]["large_payload"] = "x" * 60000
    backend = Backend(case)
    row = focused_eval.execute_case(backend, case, rig, tmp_path / "case", "fixture", "own")
    assert row["status"] == "input_budget_exceeded" and row["score"] is None
    assert len(backend.calls) == 1
