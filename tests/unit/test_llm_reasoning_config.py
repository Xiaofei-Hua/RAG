"""Verify independent RAG reasoning configuration at both provider boundaries."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest


@pytest.mark.parametrize("effort", [None, "none", "low", "medium", "high", "invalid-secret"])
@pytest.mark.parametrize("factory", ["get_llm", "create_custom_llm"])
def test_factory_serializes_only_supported_effort(monkeypatch, effort, factory):
    from langchain_openai import ChatOpenAI

    from models import llm_models as models

    requests = []

    def upstream(request):
        requests.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "fixture",
                "object": "chat.completion",
                "created": 1,
                "model": "fixture",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "17 天"},
                        "finish_reason": "stop",
                    }
                ],
            },
        )

    warning = Mock()
    monkeypatch.setattr(models.log, "warning", warning)
    monkeypatch.setattr(models, "LLM_REASONING_EFFORT", effort, raising=False)
    monkeypatch.setattr(models, "_llm_instance", None)
    with httpx.Client(transport=httpx.MockTransport(upstream)) as client:

        def build(**kwargs):
            kwargs["cache"] = False
            return ChatOpenAI(**kwargs, http_client=client)

        monkeypatch.setattr(models, "ChatOpenAI", build)
        assert getattr(models, factory)().invoke("维护周期").content == "17 天"
    assert len(requests) == 1
    if effort in ("none", "low", "medium", "high"):
        assert requests[0]["reasoning_effort"] == effort
    else:
        assert "reasoning_effort" not in requests[0]
    if effort == "invalid-secret":
        warning.assert_called_once()
        assert effort not in str(warning.call_args)


@pytest.mark.parametrize("effort", [None, "none", "high"])
def test_direct_generation_and_existing_retry_propagate_effort(monkeypatch, effort):
    from agent.skills.generate.skill import GenerateSkill
    from utils import env_utils

    monkeypatch.setattr(env_utils, "LLM_REASONING_EFFORT", effort, raising=False)
    responses = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="partial", reasoning="reason"),
                    finish_reason="length",
                )
            ]
        ),
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="complete answer", reasoning=""),
                    finish_reason="stop",
                )
            ]
        ),
    ]
    create = Mock(side_effect=responses)
    model = SimpleNamespace(
        model_name="fixture", temperature=0, client=SimpleNamespace(create=create)
    )
    assert GenerateSkill(llm=model)._invoke_with_reasoning("q", "context") == (
        "complete answer",
        "",
    )
    assert create.call_count == 2
    for call in create.call_args_list:
        assert call.kwargs["max_tokens"] == 6144
        if effort is None:
            assert "reasoning_effort" not in call.kwargs
        else:
            assert call.kwargs["reasoning_effort"] == effort
    assert create.call_args_list[1].kwargs["messages"][-1]["content"].endswith("/no_think")


def test_direct_sdk_failure_retains_langchain_fallback(monkeypatch):
    from agent.skills.generate.skill import GenerateSkill

    create = Mock(side_effect=RuntimeError("fixture failure"))
    model = SimpleNamespace(
        model_name="fixture", temperature=0, client=SimpleNamespace(create=create)
    )
    skill = GenerateSkill(llm=model)
    monkeypatch.setattr(
        type(skill),
        "chain",
        property(lambda self: SimpleNamespace(invoke=lambda value: "safe fallback")),
    )
    assert skill._invoke_with_reasoning("q", "context") == ("safe fallback", "")


@pytest.mark.parametrize("effort", [None, "none", "high"])
def test_bundle_keeps_rag_effort_independent_from_opencode(tmp_path, effort):
    from scripts.configure_phm_component import render_bundle

    bundle = tmp_path / "bundle"
    manifest = render_bundle(bundle, profile="p2", rag_reasoning_effort=effort)
    rag = json.loads((bundle / "rag.env.json").read_text())
    opencode = json.loads((bundle / "opencode/opencode.json").read_text())
    assert opencode["provider"]["phm-local"]["models"][manifest["alias"]]["options"] == {
        "reasoningEffort": "high"
    }
    if effort is None:
        assert "LLM_REASONING_EFFORT" not in rag
        assert "rag_reasoning_effort" not in manifest
    else:
        assert rag["LLM_REASONING_EFFORT"] == effort
        assert manifest["rag_reasoning_effort"] == effort


def test_invalid_bundle_effort_fails_before_writing(tmp_path):
    from scripts.configure_phm_component import render_bundle

    bundle = tmp_path / "bundle"
    with pytest.raises(ValueError):
        render_bundle(bundle, rag_reasoning_effort="invalid")
    assert not bundle.exists()


@pytest.mark.parametrize("profile,effort", [("g0", "none"), ("g1", "high")])
def test_gemma_bundle_keeps_native_and_opencode_generation_consistent(tmp_path, profile, effort):
    from scripts.configure_phm_component import render_bundle

    bundle = tmp_path / "gemma"
    manifest = render_bundle(bundle, model="gemma4:12b-it-qat", profile=profile)
    opencode = json.loads((bundle / "opencode/opencode.json").read_text())
    model = opencode["provider"]["phm-local"]["models"][manifest["alias"]]
    assert model["options"]["reasoningEffort"] == effort
    assert model["reasoning"] is (profile == "g1")
    assert model["limit"] == {"context": 65536, "output": 4096}
    assert "PARAMETER top_k 64\n" in (bundle / "Modelfile").read_text()
    assert "PARAMETER presence_penalty 0.0\n" in (bundle / "Modelfile").read_text()
