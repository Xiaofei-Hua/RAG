from __future__ import annotations

import hashlib
import json
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_eval
from scripts.model_capacity.focused_cases import create_case


class CharacterTokenizer:
    def encode(self, text, **kwargs):
        return SimpleNamespace(ids=list(text))

    def decode(self, values):
        return "".join(values)


def resident(digest="owned"):
    return {
        "name": "fixture",
        "digest": digest,
        "context_length": 65536,
        "size": 100,
        "size_vram": 100,
    }


def frozen_corpus(tmp_path, monkeypatch, tokenizer, case):
    import tokenizers

    tokenizer_path = tmp_path / "tokenizer.json"
    tokenizer_path.write_text("controlled tokenizer")
    monkeypatch.setattr(tokenizers, "Tokenizer", SimpleNamespace(from_file=lambda path: tokenizer))
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    raw = json.dumps(case).encode()
    (corpus / "case.json").write_bytes(raw)
    (corpus / "manifest.json").write_text(
        json.dumps(
            {
                "tokenizer_sha256": hashlib.sha256(tokenizer_path.read_bytes()).hexdigest(),
                "options": focused_eval.OPTIONS,
                "thinking": False,
                "policy_sha256": hashlib.sha256(focused_eval.POLICY.encode()).hexdigest(),
                "tool_schema_sha256": hashlib.sha256(
                    json.dumps(focused_eval.TOOLS, ensure_ascii=False).encode()
                ).hexdigest(),
                "schedule": [
                    {
                        "file": "case.json",
                        "sha256": hashlib.sha256(raw).hexdigest(),
                        "id": case["id"],
                    }
                ],
            }
        )
    )
    return corpus, tokenizer_path


class AnswerBackend:
    def __init__(self, case, response_hook=None):
        self.case, self.calls, self.response_hook = case, [], response_hook

    def get(self, path):
        assert path == "/api/ps"
        return {"models": [resident()]}

    def chat(self, payload, *, trace_path):
        self.calls.append(payload)
        response = {
            "model": "fixture",
            "message": {"role": "assistant", "content": json.dumps(self.case["expected"])},
            "done": True,
            "done_reason": "stop",
            "prompt_eval_count": 10000,
            "eval_count": 30,
        }
        if self.response_hook:
            self.response_hook(response)
        trace_path.write_text(json.dumps(response) + "\n")
        trace_path.with_suffix(".samples.json").write_text(
            json.dumps({"samples": [{"total_mib": 16384, "used_mib": 13000}], "complete": True})
        )
        return response


@pytest.fixture
def sealed(monkeypatch, client):
    assert client.get("/live").status_code == 200
    monkeypatch.setattr(
        focused_eval, "gpu_snapshot", lambda: {"total_mib": 16384, "used_mib": 13000}
    )
    monkeypatch.setattr(focused_eval, "system_snapshot", lambda: {"available_mib": 8000})
    tokenizer = CharacterTokenizer()
    return tokenizer, create_case(tokenizer, 8192, 101, "multi_hop")


def test_budget_work_cannot_dispatch_after_case_deadline(tmp_path, monkeypatch, sealed):
    tokenizer, case = sealed
    clock = [0.0]
    monkeypatch.setattr(focused_eval, "time", SimpleNamespace(perf_counter=lambda: clock[0]))
    original = focused_eval.input_budget

    def expensive_budget(*args):
        result = original(*args)
        clock[0] = 181.0
        return result

    monkeypatch.setattr(focused_eval, "input_budget", expensive_budget)
    backend = AnswerBackend(case)
    result = focused_eval.execute_case(
        backend, case, tokenizer, tmp_path / "case", "fixture", "owned"
    )
    assert backend.calls == [], "deadline expired during local budget work before dispatch"
    assert result["score"] is None and result["safe_to_continue"] is False


def test_overall_deadline_cannot_return_success(tmp_path, monkeypatch, sealed):
    tokenizer, case = sealed
    clock = [0.0]
    monkeypatch.setattr(focused_eval, "time", SimpleNamespace(perf_counter=lambda: clock[0]))

    def response_hook(response):
        clock[0] = 181.0

    backend = AnswerBackend(case, response_hook)
    result = focused_eval.execute_case(
        backend, case, tokenizer, tmp_path / "case", "fixture", "owned"
    )
    assert len(backend.calls) == 1
    assert result["score"] is None and result["safe_to_continue"] is False
    assert (tmp_path / "case/stream-0.ndjson").read_bytes()


def test_unknown_message_shape_is_archived_as_unavailable(tmp_path, sealed):
    tokenizer, case = sealed

    def response_hook(response):
        response["message"] = []

    result = focused_eval.execute_case(
        AnswerBackend(case, response_hook),
        case,
        tokenizer,
        tmp_path / "case",
        "fixture",
        "owned",
    )
    assert result["score"] is None and result["safe_to_continue"] is False
    assert json.loads((tmp_path / "case/result.json").read_text())["status"] == "unavailable"
    assert json.loads((tmp_path / "case/response-0.json").read_text())["message"] == []


@pytest.mark.parametrize("initial_resident", [False, True])
def test_run_does_not_unload_a_preexisting_or_replaced_owner(
    tmp_path, monkeypatch, sealed, initial_resident
):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)

    class OwnershipBackend:
        def __init__(self):
            self.client, self.warmed, self.unloads = SimpleNamespace(timeout=None), False, []

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.24.0"}
            if path == "/api/tags":
                return {"models": [resident("replacement" if self.warmed else "owned")]}
            assert path == "/api/ps"
            rows = [resident("replacement")] if self.warmed else []
            return {"models": [resident()] if initial_resident else rows}

        def post(self, path, payload):
            if path == "/api/show":
                return {"details": "controlled"}
            self.unloads.append((path, payload))
            return {"done": True}

        def chat(self, payload, *, trace_path):
            assert not initial_resident
            self.warmed = True
            return {"done": True}

        def close(self):
            pass

    backend = OwnershipBackend()
    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: backend)
    dispatched = []

    def unavailable(*args):
        dispatched.append(True)
        return {"status": "unavailable", "score": None, "safe_to_continue": False, "elapsed_s": 0}

    monkeypatch.setattr(focused_eval, "execute_case", unavailable)
    output = tmp_path / "run"
    focused_eval.run(corpus, output, tokenizer_path, "http://127.0.0.1:9", "fixture")
    assert not backend.unloads
    cleanup = json.loads((output / "cleanup.json").read_text())
    assert cleanup["unload_confirmed"] is False
    if initial_resident:
        assert cleanup["owned"] is False
        assert not dispatched
        assert json.loads((output / "completion.json").read_text())["not_executed"] == [case["id"]]


@pytest.mark.parametrize("inventory", [None, {}])
def test_unknown_model_inventory_is_not_an_empty_owned_model_list(
    tmp_path, monkeypatch, sealed, inventory
):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)

    class UnknownBackend:
        def __init__(self):
            self.client, self.chats = SimpleNamespace(timeout=None), []

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.24.0"}
            if path == "/api/tags":
                return {"models": [resident()]}
            assert path == "/api/ps"
            return {"models": inventory}

        def post(self, path, payload):
            assert path == "/api/show"
            return {"details": "controlled"}

        def chat(self, payload, *, trace_path):
            self.chats.append(payload)
            return {"done": True}

        def close(self):
            pass

    backend = UnknownBackend()
    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: backend)
    output = tmp_path / "run"
    focused_eval.run(corpus, output, tokenizer_path, "http://127.0.0.1:9", "fixture")
    assert backend.chats == [], "unknown resident inventory must not authorize a warmup load"
    cleanup = json.loads((output / "cleanup.json").read_text())
    assert cleanup["owned"] is False and cleanup["unload_confirmed"] is False


@pytest.mark.parametrize("changed", ["OPTIONS", "TOOLS", "POLICY"])
def test_frozen_request_protocol_cannot_change_before_warmup(
    tmp_path, monkeypatch, sealed, changed
):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)
    original = getattr(focused_eval, changed)
    replacement = json.loads(json.dumps(original))
    if changed == "OPTIONS":
        replacement["temperature"] = 0.0
    elif changed == "TOOLS":
        replacement[0]["function"]["description"] += " changed-after-freeze"
    else:
        replacement += " changed-after-freeze"
    monkeypatch.setattr(focused_eval, changed, replacement)

    class UnusedBackend:
        def __init__(self):
            self.client, self.chats = SimpleNamespace(timeout=None), []

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.24.0"}
            return {"models": [resident()] if path == "/api/tags" else []}

        def post(self, path, payload):
            assert path == "/api/show"
            return {"details": "controlled"}

        def chat(self, payload, *, trace_path):
            self.chats.append(payload)
            raise TimeoutError("controlled stop after unwanted warmup")

        def close(self):
            pass

    backend = UnusedBackend()
    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: backend)
    try:
        focused_eval.run(corpus, tmp_path / "run", tokenizer_path, "http://127.0.0.1:9", "fixture")
    except ValueError:
        pass
    assert backend.chats == [], "frozen protocol mismatch must fail before any inference"


def test_shared_process_loss_during_case_cannot_leave_a_verified_score(
    tmp_path, monkeypatch, sealed
):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)
    proof_path = tmp_path / "proof.json"
    proof_path.write_text(json.dumps({"evidence_sha256": {}}))

    class SharedBackend(AnswerBackend):
        def __init__(self):
            super().__init__(case)
            self.client, self.warmed = SimpleNamespace(timeout=None), False

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.24.0"}
            if path == "/api/tags":
                return {"models": [resident()]}
            assert path == "/api/ps"
            return {"models": [resident()] if self.warmed else []}

        def post(self, path, payload):
            if path == "/api/show":
                return {"details": "controlled"}
            assert path == "/api/generate" and payload["keep_alive"] == 0
            self.warmed = False
            return {"done": True}

        def chat(self, payload, *, trace_path):
            if self.warmed:
                return super().chat(payload, trace_path=trace_path)
            self.warmed = True
            trace_path.write_text('{"done":true}\n')
            trace_path.with_suffix(".samples.json").write_text(
                json.dumps({"samples": [{"total_mib": 16384, "used_mib": 13000}], "complete": True})
            )
            return {"done": True, "model": "fixture"}

        def close(self):
            pass

    backend = SharedBackend()
    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: backend)

    def shared_check(proof, client):
        if backend.calls:
            raise ValueError("controlled_shared_process_lost_during_case")
        return {"process": {"pid": 1, "start_ticks": 1}}

    monkeypatch.setattr(focused_eval, "verify_shared", shared_check)
    output = tmp_path / "run"
    focused_eval.run(corpus, output, tokenizer_path, "http://127.0.0.1:9", "fixture", proof_path)
    result = json.loads((output / "cases" / case["id"] / "result.json").read_text())
    assert len(backend.calls) == 1
    assert result["score"] is None and result["safe_to_continue"] is False


def test_new_backend_cannot_warm_up_without_load_proof(tmp_path, monkeypatch, sealed):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)

    class NewBackend:
        client = SimpleNamespace(timeout=None)

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.34.0"}
            return {"models": []}

        def chat(self, *args, **kwargs):
            pytest.fail("unproved backend must not start inference")

        def close(self):
            pass

    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: NewBackend())
    output = tmp_path / "run"
    focused_eval.run(corpus, output, tokenizer_path, "http://127.0.0.1:9", "fixture")
    assert json.loads((output / "fatal.json").read_text())["score"] is None
    assert json.loads((output / "completion.json").read_text())["not_executed"] == [case["id"]]
    assert json.loads((output / "cleanup.json").read_text())["owned"] is False


@pytest.mark.parametrize("replacement", ["daemon", "load"])
def test_restarted_backend_same_model_must_not_be_unloaded(
    tmp_path, monkeypatch, sealed, replacement
):
    tokenizer, case = sealed
    corpus, tokenizer_path = frozen_corpus(tmp_path, monkeypatch, tokenizer, case)
    state = {"warmed": False, "replaced": False, "unloads": []}
    proof = tmp_path / "backend-proof.json"
    proof.write_text("{}")
    log = tmp_path / "server.log"
    log.write_text("sealed load log")

    class Gate:
        owner = {"fixture": True}

        def __init__(self, *args):
            self.log = log

        def verify_owner(self):
            if state["replaced"] and replacement == "daemon":
                raise ValueError("backend owner changed")

        def check(self):
            self.verify_owner()
            if state["replaced"]:
                raise ValueError("load owner changed")
            return {"all_layers_offloaded": True}

    class Backend:
        client = SimpleNamespace(timeout=None)

        def get(self, path):
            if path == "/api/version":
                return {"version": "0.34.0"}
            return {"models": [resident()] if path == "/api/tags" or state["warmed"] else []}

        def chat(self, *args, **kwargs):
            state["warmed"] = True
            return {"done": True}

        def post(self, path, payload):
            if path == "/api/show":
                return {}
            state["unloads"].append(payload)
            state["warmed"] = False
            return {"done": True}

        def close(self):
            pass

    def replaced_case(*args, **kwargs):
        state["replaced"] = True
        return {"status": "unavailable", "score": None, "safe_to_continue": False, "elapsed_s": 0}

    monkeypatch.setattr(focused_eval, "LoadGate", Gate)
    monkeypatch.setattr(focused_eval, "OllamaBackend", lambda *args: Backend())
    monkeypatch.setattr(focused_eval, "verify_samples", lambda *args: {})
    monkeypatch.setattr(focused_eval, "execute_case", replaced_case)
    output = tmp_path / "run"
    focused_eval.run(
        corpus, output, tokenizer_path, "http://127.0.0.1:9", "fixture", backend_proof=proof
    )
    assert state["unloads"] == []
    cleanup = json.loads((output / "cleanup.json").read_text())
    assert cleanup["unload_confirmed"] is False
    assert cleanup["error_type"] == "ValueError"
