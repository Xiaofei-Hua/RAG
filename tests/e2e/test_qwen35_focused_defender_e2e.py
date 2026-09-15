from __future__ import annotations

import copy
import json
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_eval
from scripts.model_capacity.focused_cases import create_case


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return SimpleNamespace(ids=list(text))

    def decode(self, ids):
        return "".join(ids)


class ScriptedBackend:
    def __init__(self, tokenizer, messages):
        self.tokenizer = tokenizer
        self.messages = messages
        self.requests = []

    def get(self, path):
        assert path == "/api/ps"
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

    def chat(self, payload, *, trace_path):
        message = copy.deepcopy(self.messages[len(self.requests)])
        self.requests.append(copy.deepcopy(payload))
        trace_path.write_bytes(json.dumps(message).encode())
        trace_path.with_suffix(".samples.json").write_text(
            json.dumps({"samples": [{"total_mib": 16303, "used_mib": 13000}], "complete": True})
        )
        return {
            "model": "fixture",
            "message": message,
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": focused_eval.input_budget(self.tokenizer, payload)[
                "visible_content_lower_bound"
            ]
            + 16,
            "eval_count": 32,
            "elapsed_s": 0.01,
            "ttft_s": 0.001,
            "gpu_peak_mib": 13000,
        }


def tool_message(planned):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "function": {
                    "name": planned["name"],
                    "arguments": copy.deepcopy(planned["arguments"]),
                }
            }
        ],
    }


def final_message(case):
    return {"role": "assistant", "content": json.dumps(case["expected"]), "tool_calls": []}


@pytest.fixture
def rig(monkeypatch, client):
    assert client.get("/live").status_code == 200
    monkeypatch.setattr(
        focused_eval, "gpu_snapshot", lambda: {"total_mib": 16303, "used_mib": 13000}
    )
    monkeypatch.setattr(focused_eval, "system_snapshot", lambda: {"available_mib": 8000})
    return CharacterTokenizer()


def test_tool_return_sources_enter_only_later_requests_and_oracle_stays_private(tmp_path, rig):
    case = create_case(rig, 8192, 101, "tool_chain")
    messages = [tool_message(p) for p in case["tool_plan"]] + [final_message(case)]
    backend = ScriptedBackend(rig, messages)
    output = tmp_path / "case"
    row = focused_eval.execute_case(backend, case, rig, output, "fixture", "own")
    assert row["score"] == 1.0
    assert row["tool_protocol_correct"] is True
    for index, request in enumerate(backend.requests):
        serialized = json.dumps(request)
        assert case["oracle_canary"] not in serialized
        for stage, planned in enumerate(case["tool_plan"]):
            assert (planned["result"]["source"] in serialized) is (stage < index)
        saved = json.loads((output / f"request-{index}.json").read_text())
        assert saved["messages"] == request["messages"]


@pytest.mark.parametrize("mistake", ["wrong_first", "duplicate", "omit_all"])
def test_final_truth_does_not_erase_tool_protocol_failure(tmp_path, rig, mistake):
    case = create_case(rig, 8192, 202, "tool_chain")
    correct = [tool_message(p) for p in case["tool_plan"]]
    if mistake == "wrong_first":
        messages = [
            tool_message({"name": "lookup_weather", "arguments": {"airport": "SYNTHETIC"}})
        ] + correct
    elif mistake == "duplicate":
        messages = correct[:1] + correct
    else:
        messages = []
    backend = ScriptedBackend(rig, messages + [final_message(case)])
    row = focused_eval.execute_case(backend, case, rig, tmp_path / "case", "fixture", "own")
    assert row["answer_grade"]["strict_correct"] is True
    assert row["tool_protocol_correct"] is False
    assert row["score"] == 0.0
    assert row["safe_to_continue"] is True
    for event in row["tool_events"]:
        if event["valid"] is False:
            assert set(event["result"]) == {"error"}


@pytest.mark.parametrize("omit_tools", [False, True])
def test_neutral_background_still_requires_actual_tool_chain(tmp_path, rig, omit_tools):
    from scripts.model_capacity.context_ablation import neutralize
    from tests.unit.test_phm_context_ablation import SpaceTokenizer

    tokenizer = SpaceTokenizer()
    case = neutralize(create_case(tokenizer, 8192, 1101, "tool_chain"), tokenizer)
    messages = [] if omit_tools else [tool_message(p) for p in case["tool_plan"]]
    backend = ScriptedBackend(tokenizer, messages + [final_message(case)])
    row = focused_eval.execute_case(
        backend, case, tokenizer, tmp_path / "case", "fixture", "own", profile="p7"
    )
    assert row["score"] == (0.0 if omit_tools else 1.0)
    assert row["tool_protocol_correct"] is not omit_tools
    assert all(case["oracle_canary"] not in json.dumps(p) for p in backend.requests)


@pytest.mark.parametrize("profile", ["p2", "p6", "g1", "g3", "p7", "p9", "p11", "p12", "p13"])
def test_thinking_profile_preserves_reasoning_across_dependent_tool_rounds(tmp_path, rig, profile):
    case = create_case(rig, 4096, 1101, "tool_chain")
    messages = [tool_message(p) for p in case["tool_plan"]] + [final_message(case)]
    for index, message in enumerate(messages):
        message["thinking"] = f"private reasoning stage {index}"
    backend = ScriptedBackend(rig, messages)
    row = focused_eval.execute_case(
        backend, case, rig, tmp_path / "case", "fixture", "own", profile=profile
    )
    assert row["score"] == 1 and row["profile"] == profile
    for index, request in enumerate(backend.requests):
        assert request["messages"][0]["content"] == focused_eval.profile_policy(profile)
        assert case["oracle_canary"] not in json.dumps(request)
        assert request["think"] is True
        assert request["options"]["num_predict"] == (8192 if profile in ("p12", "p13") else 4096)
        prior = [m for m in request["messages"] if m["role"] == "assistant"]
        assert [m["thinking"] for m in prior] == [
            f"private reasoning stage {i}" for i in range(index)
        ]


@pytest.mark.parametrize("fail_at", [1, 2, 3])
def test_backend_load_failure_cannot_be_scored_as_model_failure(tmp_path, rig, fail_at):
    case = create_case(rig, 8192, 101, "tool_chain")
    backend = ScriptedBackend(
        rig, [tool_message(p) for p in case["tool_plan"]] + [final_message(case)]
    )
    calls = []

    def check():
        calls.append(len(calls) + 1)
        if len(calls) == fail_at:
            raise ValueError("controlled_stale_load")
        return {"all_layers_offloaded": True, "physical_gpu_fraction": None}

    row = focused_eval.execute_case(
        backend, case, rig, tmp_path / "case", "fixture", "own", load_check=check
    )
    assert row["score"] is None
    assert row["safe_to_continue"] is False
    assert row["status"] == "unavailable"
    assert len(backend.requests) == fail_at // 2
