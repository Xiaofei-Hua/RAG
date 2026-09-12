from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.configure_phm_component import build_launch, normalize_retrieval, render_bundle


def test_generated_config_is_consumed_by_launchers(tmp_path):
    bundle = tmp_path / "bundle"
    manifest = render_bundle(
        bundle,
        model="qwen3.5:4b",
        context=65536,
        ollama_port=11439,
        rag_port=8013,
        web_port=5187,
    )
    parent_env = {"PATH": "/bin", "OPENAI_API_KEY": "sentinel-not-a-real-key"}
    rag = build_launch(bundle, "rag", parent_env)
    opencode = build_launch(bundle, "opencode", parent_env)
    assert rag["env"]["OPENAI_BASE_URL"] == "http://127.0.0.1:11439/v1"
    assert rag["env"]["LLM_MODEL"] == manifest["alias"]
    assert rag["argv"][-2:] == ["--port", "8013"]
    assert "sentinel-not-a-real-key" not in json.dumps([rag, opencode])
    config = json.loads((bundle / "opencode" / "opencode.json").read_text())
    assert config["model"] == config["small_model"] == f"phm-local/{manifest['alias']}"
    model = config["provider"]["phm-local"]["models"][manifest["alias"]]
    assert model["limit"] == {"context": 65536, "output": 8192}
    ollama = build_launch(bundle, "ollama", parent_env)
    assert ollama["env"]["OLLAMA_NUM_PARALLEL"] == "1"
    assert ollama["env"]["OLLAMA_MAX_LOADED_MODELS"] == "1"
    assert "NUM_PARALLEL" not in ollama["env"]


def test_component_launchers_bind_only_loopback(tmp_path):
    bundle = tmp_path / "bundle"
    render_bundle(bundle)
    for service, flag in [("rag", "--host"), ("web", "--host"), ("opencode", "--hostname")]:
        launch = build_launch(bundle, service, {"PATH": "/bin"})
        assert launch["argv"][launch["argv"].index(flag) + 1] == "127.0.0.1"
        assert "0.0.0.0" not in json.dumps(launch)
    assert "--strictPort" in build_launch(bundle, "web", {})["argv"]


def test_rag_preserves_existing_home_required_by_native_milvus(tmp_path):
    bundle = tmp_path / "bundle"
    render_bundle(bundle)
    launch = build_launch(
        bundle, "rag", {"HOME": "/existing-user-home", "OPENAI_API_KEY": "sentinel"}
    )
    assert launch["env"]["HOME"] == "/existing-user-home"
    assert "OPENAI_API_KEY" not in launch["env"]


def test_opencode_launch_does_not_inherit_user_config_or_secrets(tmp_path):
    bundle = tmp_path / "bundle"
    render_bundle(bundle)
    launch = build_launch(
        bundle,
        "opencode",
        {
            "PATH": "/bin",
            "HOME": "/sentinel-home",
            "OPENCODE_CONFIG": "/sentinel.json",
            "ANTHROPIC_API_KEY": "sentinel",
            "XDG_CONFIG_HOME": "/sentinel-config",
        },
    )
    assert "sentinel" not in json.dumps(launch)
    assert "HOME" not in launch["env"]
    assert launch["env"]["OPENCODE_DISABLE_PROJECT_CONFIG"] == "true"
    assert launch["env"]["OPENCODE_DISABLE_CLAUDE_CODE_PROMPT"] == "true"
    for key in ["XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "OPENCODE_CONFIG_DIR"]:
        assert Path(launch["env"][key]).is_relative_to(bundle)
    config = json.loads((bundle / "opencode" / "opencode.json").read_text())
    assert config["enabled_providers"] == ["phm-local"]
    assert config["permission"]["*"] == "deny"
    assert config["permission"]["external_directory"] == "deny"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"context": 8192},
        {"context": 65537},
        {"model": "bad\nSYSTEM bad"},
        {"rag_port": 0},
        {"rag_port": 11435},
        {"reranker_device": "invalid"},
    ],
)
def test_invalid_component_config_is_rejected_without_files(tmp_path, kwargs):
    target = tmp_path / "bundle"
    with pytest.raises(ValueError):
        render_bundle(target, **kwargs)
    assert not target.exists()


def test_component_config_never_overwrites_existing_directory(tmp_path):
    marker = tmp_path / "keep"
    marker.write_text("untouched")
    with pytest.raises(FileExistsError):
        render_bundle(tmp_path)
    assert marker.read_text() == "untouched"


def test_empty_retrieval_and_absent_scores_remain_unknown():
    empty = normalize_retrieval({"query": "x", "results": [], "total": 0, "retrieval_time_ms": 1})
    assert empty["transport_available"] is True
    assert empty["retrieval_status"] == "empty_or_unavailable"
    assert empty["score"] is None
    result = normalize_retrieval(
        {
            "query": "x",
            "total": 1,
            "retrieval_time_ms": 1,
            "results": [{"content": "evidence", "source": "fixture", "score": 0.0}],
        }
    )
    assert result["results"][0]["retrieval_score"] is None
    assert result["results"][0]["rerank_score"] is None


@pytest.mark.parametrize(
    "value",
    [
        {},
        {"results": "wrong"},
        {
            "query": "x",
            "results": [{"content": {}}],
            "total": 1,
            "retrieval_time_ms": 1,
        },
    ],
)
def test_malformed_retrieval_is_not_reported_as_evidence(value):
    with pytest.raises(ValueError):
        normalize_retrieval(value)


def test_nested_bundle_output_creates_parents_and_preserves_existing_bundle(tmp_path):
    target = tmp_path / "nested" / "bundle"
    manifest = render_bundle(target)
    config = json.loads((target / "opencode" / "opencode.json").read_text())
    assert config["provider"]["phm-local"]["models"][manifest["alias"]]["options"] == {
        "reasoningEffort": "none"
    }
    with pytest.raises(FileExistsError):
        render_bundle(target)
