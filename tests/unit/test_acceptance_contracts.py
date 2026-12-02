"""Quality and latency reports retain unknowns, failures and isolated identities."""

import asyncio
import json
import subprocess
from pathlib import Path

import httpx
import pytest


def test_identity_probe_precedes_existing_spa_routes(monkeypatch):
    from fastapi import FastAPI
    from fastapi.responses import HTMLResponse
    from fastapi.testclient import TestClient

    from scripts import acceptance_runtime as runtime

    app = FastAPI()

    @app.get("/{path:path}")
    def spa(path):
        return HTMLResponse("<html>application</html>")

    monkeypatch.setattr(runtime, "loaded_identity", lambda: {"embedding": "actual-loaded-model"})
    runtime.install_identity_probe(app)
    with TestClient(app) as client:
        response = client.get("/_acceptance/identity")
        assert response.status_code == 200
        assert response.json() == {"embedding": "actual-loaded-model"}
        assert client.get("/application").text == "<html>application</html>"


@pytest.mark.parametrize("metric", ["faithfulness", "hallucination_score", "context_recall"])
@pytest.mark.parametrize("index", [0, 1, 2])
def test_judge_full_coverage_golden(tmp_path, monkeypatch, metric, index):
    from agent.eval.judge import JudgeVerdict, LLMJudge

    cases = json.loads(
        (Path(__file__).parents[1] / "fixtures/closure_judge_coverage.json").read_text()
    )
    case = cases[index]
    judge = LLMJudge(cache_path=str(tmp_path / "judge.db"))
    verdicts = iter(None if item is None else JudgeVerdict(item) for item in case["verdicts"])
    monkeypatch.setattr("agent.eval.judge.split_claims", lambda _: ["first claim", "second claim"])
    monkeypatch.setattr(judge, "_entail", lambda *_: next(verdicts))
    try:
        score, reason = getattr(judge, metric)("answer", ["context"])
        assert score == case[metric]
        for fragment in (
            "total=2",
            f"judged={case['judged']}",
            f"unknown={2 - case['judged']}",
            f"coverage={case['coverage']:.3f}",
        ):
            assert fragment in reason
    finally:
        judge.close()


@pytest.mark.parametrize(
    "events,ok",
    [
        (
            [{"type": "token", "content": "answer"}, {"type": "done", "full_response": "answer"}],
            True,
        ),
        ([{"type": "token", "content": "answer"}], False),
        ([{"type": "token", "content": ""}, {"type": "done", "full_response": ""}], False),
        (
            [
                {"type": "token", "content": "answer"},
                {"type": "error"},
                {"type": "done", "full_response": "answer"},
            ],
            False,
        ),
        (
            [
                {"type": "token", "content": "answer"},
                {"type": "done", "full_response": "different"},
            ],
            False,
        ),
        (
            [
                {"type": "token", "content": "answer"},
                {"type": "done", "full_response": "answer"},
                {"type": "done", "full_response": "answer"},
            ],
            False,
        ),
    ],
)
def test_sse_success_requires_checked_body_and_single_completion(events, ok):
    from scripts.load_test import run_one

    async def exercise():
        body = "".join("data: " + json.dumps(event) + "\n\n" for event in events)
        transport = httpx.MockTransport(lambda _: httpx.Response(200, text=body))
        async with httpx.AsyncClient(transport=transport) as client:
            return await run_one(
                client, asyncio.Semaphore(1), "http://test/stream", "query", "fast"
            )

    result = asyncio.run(exercise())
    assert result.ok is ok
    if not any(event.get("content", "").strip() for event in events):
        assert result.ttft_ms is None
    if ok:
        assert result.answer == "answer" and result.ttft_ms is not None


def test_no_success_is_unknown_latency_and_all_attempts_stay_in_denominator():
    from scripts.acceptance_support import summarize_samples
    from scripts.load_test import Sample, percentile

    assert percentile([], 0.95) is None
    report = summarize_samples([Sample(False, 500, 5, None, 0)], [None])
    assert report["attempted"] == report["failed"] == report["unknown"] == 1
    assert report["quality_evaluable"] == report["quality_pass"] == 0
    assert report["quality_pass_rate_all"] == 0
    assert report["quality_pass_rate_evaluable"] is None
    assert report["latency_ms"]["p95"] is None


def test_manual_only_case_keeps_observation_with_unknown_keyword_quality():
    from scripts.acceptance_support import summarize_samples
    from scripts.load_test import Sample
    from scripts.run_acceptance import quality

    case = {"id": "manual-only", "manual_required": ["保留有依据的数值与正文引用"]}
    sample = Sample(True, 200, 12, 4, 1, answer="额定电压为8 V。[证据1]")
    verdict = quality(case, sample)
    assert verdict is None
    report = summarize_samples([sample], [verdict])
    assert report["attempted"] == report["succeeded"] == report["unknown"] == 1
    assert report["quality_evaluable"] == report["quality_pass"] == 0
    assert report["latency_ms"]["p50"] == 12
    assert sample.answer == "额定电压为8 V。[证据1]"


def test_fingerprint_includes_untracked_source(tmp_path, monkeypatch):
    from scripts import run_paired_benchmark as paired

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "commit",
            "--allow-empty",
            "-qm",
            "base",
        ],
        check=True,
    )
    monkeypatch.setattr(paired, "ROOT", tmp_path)
    source = tmp_path / "new.py"
    source.write_text("value = 1\n")
    first = paired._worktree_fingerprint()
    source.write_text("value = 2\n")
    assert paired._worktree_fingerprint() != first


def test_acceptance_root_refuses_reuse_and_outside_paths(tmp_path):
    from scripts.acceptance_support import create_run_root, validate_paths

    root = create_run_root(tmp_path / "new")
    with pytest.raises(ValueError, match="exists"):
        create_run_root(root)
    with pytest.raises(ValueError, match="outside"):
        validate_paths(root, {"bad": tmp_path / "outside.db"})
    validate_paths(root, {"good": root / "data" / "registry.db"})


def test_runtime_environment_discards_inherited_secrets_and_disables_dotenv(tmp_path, monkeypatch):
    from scripts.acceptance_runtime import ENV_PATHS, runtime_environment

    monkeypatch.setenv("DASHSCOPE_API_KEY", "must-not-be-inherited")
    monkeypatch.setenv("RAG_E2E_FAKES", "1")
    env = runtime_environment(tmp_path, "qwen3:14b", str(tmp_path), str(tmp_path))
    assert "DASHSCOPE_API_KEY" not in env
    assert env["RAG_E2E_FAKES"] == "0"
    assert env["EMBEDDING_PROVIDER"] == "local"
    assert env["PYTHON_DOTENV_DISABLED"] == "1"
    assert all(Path(env[key]).is_relative_to(tmp_path) for key in ENV_PATHS)
    (tmp_path / ".env").write_text("SHOULD_NOT_LOAD=yes\n")
    result = subprocess.run(
        [
            __import__("sys").executable,
            "-c",
            "import os; from dotenv import load_dotenv; load_dotenv('.env'); assert 'SHOULD_NOT_LOAD' not in os.environ",
        ],
        cwd=tmp_path,
        env=env,
        check=False,
        capture_output=True,
    )
    assert result.returncode == 0


def test_memory_failure_and_timeout_are_retained_in_final_gate(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from scripts import run_acceptance
    from scripts.acceptance_support import validate_memory_report

    assert validate_memory_report({"error": "runtime_failed"})["passed"] is False
    assert validate_memory_report({"samples": [{"count": 0, "returned": None}]})["unknown"] == 6
    args = SimpleNamespace(model="local", embedding=str(tmp_path), reranker=str(tmp_path))

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("child", 300)

    monkeypatch.setattr(run_acceptance.subprocess, "run", timeout)
    report = run_acceptance.measure_memory(args, tmp_path)
    assert report["error"] == "TimeoutExpired"
    assert report["summary"]["passed"] is False and report["summary"]["unknown"] == 6


@pytest.mark.parametrize(
    "metadata",
    [
        {"refused": True, "degradation_code": "publication_unavailable"},
        {"refused": True, "request_cost": {"stopped": True}},
        {"refused": True, "retrieval_diagnostics": {"publication": {"available": False}}},
    ],
)
def test_system_failure_is_not_correct_unanswerable(metadata):
    from scripts.load_test import Sample
    from scripts.run_acceptance import quality

    sample = Sample(True, 200, 10, 5, 1, answer="无法回答", metadata=metadata)
    assert quality({"unanswerable": True}, sample) is None
    sample.metadata = {"refused": True, "retrieval_diagnostics": {"state": "empty"}}
    assert quality({"unanswerable": True}, sample) is True


def test_model_probe_failure_retains_unknown_identity(monkeypatch):
    from scripts.run_acceptance import ollama_identity

    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("private endpoint detail")

    monkeypatch.setattr(httpx.Client, "get", unavailable)
    result = ollama_identity("local-model")
    assert result["digest"] == "unknown" and result["loaded"] == []
    assert result["error"] == "ConnectError" and "private" not in json.dumps(result)


@pytest.mark.parametrize("benchmark", [False, True])
def test_runtime_bootstrap_effective_paths_are_isolated(tmp_path, benchmark):
    import sys

    from scripts.acceptance_runtime import runtime_environment

    root = tmp_path / "runtime"
    root.mkdir()
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "config.json").write_text("{}")
    (root / ".env").write_text("BOOTSTRAP_POISON=loaded\n")
    env = runtime_environment(root, "local", str(assets), str(assets))
    env.update(EMBEDDING_DEVICE="cpu", BGE_M3_DEVICE="cpu", RERANKER_DEVICE="cpu")
    code = (
        "from pathlib import Path; import os; from scripts.acceptance_runtime import configure; "
        f"configure(Path.cwd(), local_required={not benchmark}); "
        "assert 'BOOTSTRAP_POISON' not in os.environ"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=root, env=env, capture_output=True)
    assert result.returncode == 0, result.stderr.decode()[-1000:]
    paths = json.loads((root / "effective_paths.json").read_text())
    assert len(paths) >= 25 and all(Path(value).is_relative_to(root) for value in paths.values())
    assert (root / "sessions.db").is_file()


def test_paired_model_drift_or_missing_identity_blocks_comparison():
    from scripts.run_paired_benchmark import identities_comparable

    first = {"model_identity": {"comparison_eligible": True, "before": {"weights": "one"}}}
    second = {"model_identity": {"comparison_eligible": True, "before": {"weights": "two"}}}
    assert identities_comparable([first, first]) is True
    assert identities_comparable([first, second]) is False
    assert identities_comparable([first, {}]) is False


@pytest.mark.parametrize(
    "variant",
    ["known", "unknown", "wrong_loaded", "changed_after", "matching_origin", "wrong_origin"],
)
def test_final_identity_gate_keeps_report_on_unknown_or_changed(tmp_path, monkeypatch, variant):
    from types import SimpleNamespace

    from scripts import run_acceptance as runner

    calls = []

    def weights(path):
        calls.append(path)
        value = "unknown" if variant == "unknown" else "one"
        if variant == "changed_after" and len(calls) > 2:
            value = "two"
        return {"identity": value, "resolved": path}

    monkeypatch.setattr(runner, "weights_identity", weights)
    monkeypatch.setattr(runner, "_worktree_fingerprint", lambda: "code")
    monkeypatch.setattr(runner, "hardware", lambda: {})
    monkeypatch.setattr(runner, "ollama_identity", lambda *args: {"digest": "llm"})

    async def scenario(*args):
        return {
            "passes": [{"summary": {"quality_pass": 4}}],
            "loaded": {
                "llm": "wrong" if variant == "wrong_loaded" else "local",
                "llm_matches_endpoint": variant == "matching_origin",
                "embedding": "embedding",
                "reranker": "reranker",
            },
            "ollama_after": {"loaded": [{"name": "local", "digest": "llm"}]},
        }

    monkeypatch.setattr(runner, "measure_scenario", scenario)
    args = SimpleNamespace(
        output=tmp_path / "report",
        model="local",
        embedding="embedding",
        reranker="reranker",
        modes=["fast"],
        concurrencies=[1],
        skip_memory=True,
    )
    if variant.endswith("_origin"):
        args.ollama_origin = "http://127.0.0.1:12122"
    result = asyncio.run(runner.run(args))
    report = json.loads((args.output / "acceptance.json").read_text())
    eligible = variant in {"known", "matching_origin"}
    assert report["comparison_eligible"] is eligible
    assert result == (0 if eligible else 1)


@pytest.mark.parametrize("failed", [False, True])
def test_fixture_ingestion_waits_for_index_and_cleanup_before_next_upload(monkeypatch, failed):
    from unittest.mock import AsyncMock

    from scripts import run_acceptance as acceptance

    corpus = {"one.txt": "first", "two.txt": "second"}
    uploaded = []
    polls = {}
    events = []

    def handler(request):
        path = request.url.path
        if request.method == "POST":
            assert not uploaded or events[-1] == ("idle", uploaded[-1])
            identity = str(len(uploaded) + 1)
            uploaded.append(identity)
            events.append(("upload", identity))
            return httpx.Response(200, json={"id": identity})
        if path == "/api/documents":
            identity = uploaded[-1]
            polls[identity] = polls.get(identity, 0) + 1
            status = "processing" if polls[identity] == 1 else "failed" if failed else "indexed"
            return httpx.Response(200, json={"documents": [{"id": identity, "status": status}]})
        if path == "/_acceptance/identity":
            events.append(("idle", uploaded[-1]))
            return httpx.Response(200, json={})
        identity = path.split("/")[-2]
        events.append(("original", identity))
        return httpx.Response(200, content=list(corpus.values())[int(identity) - 1].encode())

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await acceptance.ingest(client, "http://test", corpus)

    monkeypatch.setattr(acceptance.asyncio, "sleep", AsyncMock())
    if failed:
        with pytest.raises(RuntimeError, match="ingestion failed"):
            asyncio.run(exercise())
        assert uploaded == ["1"]
    else:
        asyncio.run(exercise())
        assert events == [
            ("upload", "1"),
            ("original", "1"),
            ("idle", "1"),
            ("upload", "2"),
            ("original", "2"),
            ("idle", "2"),
        ]


@pytest.mark.parametrize("failed", [False, True])
def test_setup_lock_includes_cleanup_and_identity_barrier(monkeypatch, failed):
    from concurrent.futures import ThreadPoolExecutor, TimeoutError
    from threading import Event, Lock

    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from scripts import acceptance_runtime as runtime

    published, release, cleaned, second_started = Event(), Event(), Event(), Event()
    order = []

    def process(index):
        order.append(("start", index))
        try:
            if index == 1:
                published.set()
                assert release.wait(2)
                if failed:
                    raise RuntimeError("setup failed")
        finally:
            order.append(("clean", index))
            if index == 1:
                cleaned.set()

    lock = Lock()
    wrapped = runtime.serialize_ingestion(process, lock)

    def identity():
        assert cleaned.is_set()
        return {"ready": True}

    monkeypatch.setattr(runtime, "loaded_identity", identity)
    app = FastAPI()
    runtime.install_identity_probe(app, preparation_lock=lock)

    def second():
        second_started.set()
        wrapped(2)

    with TestClient(app) as client, ThreadPoolExecutor(max_workers=3) as pool:
        first = pool.submit(wrapped, 1)
        assert published.wait(2)
        next_job = pool.submit(second)
        assert second_started.wait(2)
        probe = pool.submit(client.get, "/_acceptance/identity")
        try:
            with pytest.raises(TimeoutError):
                next_job.result(timeout=0.05)
            with pytest.raises(TimeoutError):
                probe.result(timeout=0.05)
        finally:
            release.set()
        if failed:
            with pytest.raises(RuntimeError, match="setup failed"):
                first.result(timeout=2)
        else:
            first.result(timeout=2)
        next_job.result(timeout=2)
        assert probe.result(timeout=2).json() == {"ready": True}
    assert order.index(("clean", 1)) < order.index(("start", 2))


@pytest.mark.parametrize("origin", ["http://127.0.0.1:19444", "http://[::1]:19444/"])
def test_cli_origin_routes_app_and_model_probes(monkeypatch, tmp_path, origin):
    import sys

    from scripts import run_acceptance as runner

    actual = origin.rstrip("/")
    observed = []

    def probe(_model, base):
        observed.append(base)
        return {"digest": "local"}

    async def inspect(args):
        environment = runner.scenario_environment(args, tmp_path)
        assert environment["OPENAI_BASE_URL"] == actual + "/v1"
        assert environment["LLM_INFERENCE_ENGINE"] == "ollama"
        assert runner.provider_identity(args)["digest"] == "local"
        return 0

    monkeypatch.setattr(
        sys, "argv", ["runner", "--output", str(tmp_path), "--ollama-origin", origin]
    )
    monkeypatch.setattr(runner, "ollama_identity", probe)
    monkeypatch.setattr(runner, "run", inspect)
    assert runner.main() == 0
    assert observed == [actual]


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.test",
        "http://user@localhost:9999",
        "http://127.0.0.1:9999/v1",
        "http://localhost:9999/?q=1",
        "http://[::1]:65536",
    ],
)
def test_acceptance_origin_requires_local_http_root(origin):
    import argparse

    from scripts import run_acceptance as runner

    with pytest.raises(argparse.ArgumentTypeError):
        runner.parse_ollama_origin(origin)


def test_native_identity_records_runner_version_at_selected_origin(monkeypatch):
    from scripts.run_acceptance import ollama_identity

    origin = "http://127.0.0.1:19445"
    endpoints = {
        "/api/tags": {"models": [{"name": "qwen", "digest": "weights"}]},
        "/api/ps": {"models": [{"name": "qwen", "digest": "weights", "size_vram": 8}]},
        "/api/version": {"version": "alternate-runner"},
    }
    called = set()

    def get(_client, url):
        request = httpx.Request("GET", url)
        assert url.startswith(origin + "/")
        path = request.url.path
        called.add(path)
        return httpx.Response(200, request=request, json=endpoints[path])

    monkeypatch.setattr(httpx.Client, "get", get)
    identity = ollama_identity("qwen", origin)
    assert identity["digest"] == "weights"
    assert identity["version"] == "alternate-runner"
    assert called == set(endpoints)


def test_application_defaults_reach_child_without_policy_overrides(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from core.rag_architecture import PERSONAL_OPTIONS
    from scripts import run_acceptance as runner
    from scripts.control_call_options import policy_environment

    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "false")
    args = SimpleNamespace(model="m", embedding="e", reranker="r", application_defaults=True)
    env = runner.scenario_environment(args, tmp_path)
    assert "RAG_ARCHITECTURE" not in env
    assert PERSONAL_OPTIONS.keys().isdisjoint(env)
    assert policy_environment(args) == {}
    args.application_defaults = False
    args.fast_no_think = True
    env = runner.scenario_environment(args, tmp_path)
    assert env["RAG_ARCHITECTURE"] == "configured"
    assert env["FAST_LLM_NO_THINK_ENABLED"] == "true"
    assert env["DEEP_COMPARISON_PLAN_ENABLED"] == "false"


def test_isolated_ablation_preserves_independent_configured_policy(tmp_path):
    from scripts.acceptance_runtime import runtime_environment

    environment = runtime_environment(tmp_path, "qwen3.5:9b", str(tmp_path), str(tmp_path))
    assert environment["RAG_ARCHITECTURE"] == "configured"
