"""Exercise shared final-generation rules on actual SDK and LangChain payloads."""

import asyncio
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from langchain_openai import ChatOpenAI
from openai import OpenAI

from agent.skills.generate.skill import GenerateSkill, GenerateSkillConfig

GOLDEN = json.loads(
    (Path(__file__).parents[1] / "fixtures/deep_shared_generation.json").read_text()
)


@pytest.fixture
def wire(monkeypatch):
    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    monkeypatch.setenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED", "true")
    monkeypatch.setenv("OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED", "false")
    monkeypatch.setattr("utils.env_utils.OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr("utils.env_utils.LLM_MODEL", "qwen3.5:9b")
    monkeypatch.setattr("utils.env_utils.LLM_TEMPERATURE", 0)
    state = SimpleNamespace(seen=[], destinations=[], mode="ok")

    def handle(request):
        body = json.loads(request.content)
        state.seen.append(body)
        state.destinations.append(str(request.url))
        n = len(state.seen)
        if state.mode == "connect" and n == 1:
            raise httpx.ConnectError("unavailable", request=request)
        if state.mode in {"reject", "reject_then_fail"} and body.get("reasoning_effort"):
            return httpx.Response(400, json={"error": {"message": "unsupported parameter"}})
        if state.mode == "reject_then_fail":
            return httpx.Response(503, json={"error": {"message": "unavailable"}})
        if state.mode == "length_reject" and n == 2:
            return httpx.Response(400, json={"error": {"message": "unsupported parameter"}})
        answer = "暮云泵的额定压力高于晨星泵。[证据1][证据2]"
        finish = "length" if state.mode == "length_reject" and n == 1 else "stop"
        meta = {"id": "shared", "model": "qwen3.5:9b", "created": 0}
        if body.get("stream"):
            row = meta | {
                "object": "chat.completion.chunk",
                "choices": [{"index": 0, "delta": {"content": answer}, "finish_reason": finish}],
            }
            return httpx.Response(200, text="data: " + json.dumps(row) + "\n\ndata: [DONE]\n\n")
        return httpx.Response(
            200,
            json=meta
            | {
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": answer},
                        "finish_reason": finish,
                    }
                ]
            },
        )

    sync = httpx.Client(transport=httpx.MockTransport(handle))
    asynchronous = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    state.llm = ChatOpenAI(
        model="qwen3.5:9b",
        base_url="http://127.0.0.1:11434/v1",
        api_key="test-only",
        temperature=0,
        max_tokens=4096,
        max_retries=0,
        http_client=sync,
        http_async_client=asynchronous,
    )
    state.clients = (sync, asynchronous)
    state.skill = GenerateSkill(llm=state.llm)
    monkeypatch.setattr(
        "openai.OpenAI", lambda **kw: OpenAI(**({"http_client": sync, "max_retries": 0} | kw))
    )
    yield state
    sync.close()
    asyncio.run(asynchronous.aclose())


def invoke(wire, entry, case=None):
    case = case or GOLDEN[0]
    values = {key: case[key] for key in ("question", "context")}
    if entry == "sdk":
        return wire.skill._invoke_with_reasoning(**values)[0]
    if entry == "chain":
        return wire.skill.chain.invoke(values)

    async def run():
        return "".join([part async for part in wire.skill.chain.astream(values)])

    return asyncio.run(run())


@pytest.mark.parametrize("entry", ["sdk", "chain", "stream"])
@pytest.mark.parametrize("case", GOLDEN)
def test_shared_golden_reaches_each_real_transport(wire, entry, case):
    assert invoke(wire, entry, case)
    assert len(wire.seen) == 1
    body = wire.seen[0]
    assert body["messages"] == case["messages"]
    assert body["reasoning_effort"] == "none"
    assert body["temperature"] == 0
    assert body["model"] == "qwen3.5:9b"
    if entry == "sdk":
        assert body["max_tokens"] == 6144
        assert "max_completion_tokens" not in body
    else:
        assert body["max_completion_tokens"] == 4096
        assert "max_tokens" not in body


@pytest.mark.parametrize("entry", ["sdk", "stream"])
@pytest.mark.parametrize("reason", ["disabled", "config", "profile", "missing", "external"])
def test_ineligible_generation_keeps_original_policy(wire, monkeypatch, entry, reason):
    from core.prompts.domain_profile import get_active_profile

    profile = copy.deepcopy(get_active_profile())
    if reason == "disabled":
        monkeypatch.delenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED")
    elif reason == "config":
        wire.skill._skill_config = GenerateSkillConfig(system_prompt="定制系统规则")
    elif reason in {"profile", "missing"}:
        profile.prompts["fast_evidence_led_rules"] = "定制完整规则" if reason == "profile" else ""
        monkeypatch.setattr("agent.skills.generate.skill.get_active_profile", lambda: profile)
        monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    else:
        monkeypatch.setattr("utils.env_utils.OPENAI_BASE_URL", "https://example.invalid/v1")
        wire.llm.openai_api_base = "https://example.invalid/v1"
    assert invoke(wire, entry)
    assert len(wire.seen) == 1
    assert "reasoning_effort" not in wire.seen[0]
    config = wire.skill._skill_config
    assert wire.seen[0]["messages"] == [
        {"role": "system", "content": config.system_prompt},
        {
            "role": "user",
            "content": config.human_prompt.format(
                **{key: GOLDEN[0][key] for key in ("question", "context")}
            ),
        },
    ]


@pytest.mark.parametrize("failure", [False, True])
def test_rejected_sdk_option_is_not_reintroduced_by_fallback(wire, failure):
    wire.mode = "reject_then_fail" if failure else "reject"
    if failure:
        with pytest.raises(Exception, match="unavailable"):
            invoke(wire, "sdk")
    else:
        assert invoke(wire, "sdk")
    assert len(wire.seen) == 2
    first, fallback = wire.seen
    assert first["reasoning_effort"] == "none"
    assert "reasoning_effort" not in fallback
    assert first["messages"] == fallback["messages"] == GOLDEN[0]["messages"]
    assert first["max_tokens"] == 6144
    assert fallback["max_completion_tokens"] == 4096 and "max_tokens" not in fallback
    wire.mode = "ok"
    assert invoke(wire, "chain")
    assert wire.seen[-1]["reasoning_effort"] == "none"


def test_length_retry_rejection_uses_the_same_local_fallback(wire):
    wire.mode = "length_reject"
    assert invoke(wire, "sdk")
    assert len(wire.seen) == 3
    assert [p.get("reasoning_effort") for p in wire.seen] == ["none", "none", None]
    assert [p.get("max_tokens") for p in wire.seen] == [6144, 6144, None]
    assert wire.seen[-1]["max_completion_tokens"] == 4096
    assert wire.seen[-1]["messages"] == GOLDEN[0]["messages"]


def test_regular_sdk_failure_keeps_candidate_rules(wire):
    wire.mode = "connect"
    assert invoke(wire, "sdk")
    assert len(wire.seen) == 2
    assert all(p["messages"] == GOLDEN[0]["messages"] for p in wire.seen)
    assert all(p.get("reasoning_effort") == "none" for p in wire.seen)


def test_expired_rejected_request_does_not_call_fallback(wire, monkeypatch):
    from core import request_budget as work

    wire.mode = "reject"
    budget = work.RequestBudget(timeout=1, clock=lambda: len(wire.seen) * 2.0)
    monkeypatch.setattr(work, "current_budget", lambda: budget)
    with pytest.raises(work.BudgetExceeded):
        invoke(wire, "sdk")
    assert len(wire.seen) == 1


def test_concurrent_requests_keep_independent_evidence(wire):
    async def run():
        await asyncio.gather(
            *(
                wire.skill.chain.ainvoke({key: c[key] for key in ("question", "context")})
                for c in GOLDEN
            )
        )

    asyncio.run(run())
    assert len(wire.seen) == 2
    assert [p["messages"] for p in wire.seen] == [c["messages"] for c in GOLDEN]


@pytest.mark.parametrize("entry", ["sdk", "stream"])
@pytest.mark.parametrize(
    "host,endpoint,model,shared",
    [
        ("http://127.0.0.1:11434/v1", "https://different.invalid/v1", "qwen3.5:9b", False),
        ("http://127.0.0.1:11434/v1", "http://127.0.0.1:11434/v1", "other:9b", False),
        ("https://different.invalid/v1", "http://127.0.0.1:11434/v1", "qwen3.5:9b", True),
    ],
)
def test_fixed_preset_uses_the_actual_client(
    wire, monkeypatch, entry, host, endpoint, model, shared
):
    from dataclasses import replace

    from utils import env_utils

    monkeypatch.setattr(env_utils, "OPENAI_BASE_URL", host)
    monkeypatch.delenv("DEEP_EVIDENCE_LED_GENERATION_ENABLED")
    monkeypatch.setenv("RAG_ARCHITECTURE", "personal")
    monkeypatch.setattr(
        env_utils,
        "_EMBEDDING_SETTINGS",
        replace(env_utils._EMBEDDING_SETTINGS, provider="local", is_bge_m3=True),
    )
    model_client = ChatOpenAI(
        base_url=endpoint,
        model=model,
        api_key="test-only",
        max_retries=0,
        http_client=wire.clients[0],
        http_async_client=wire.clients[1],
    )
    wire.skill = GenerateSkill(llm=model_client)
    assert invoke(wire, entry)
    assert wire.destinations == [endpoint + "/chat/completions"]
    assert wire.seen[0]["model"] == model
    if shared:
        assert wire.seen[0]["reasoning_effort"] == "none"
        assert wire.seen[0]["messages"] == GOLDEN[0]["messages"]
    else:
        assert "reasoning_effort" not in wire.seen[0]
        assert wire.seen[0]["messages"][0]["content"] == wire.skill._skill_config.system_prompt


@pytest.mark.parametrize("entry", ["sdk", "stream", "retry"])
@pytest.mark.parametrize(
    "other,is_mixed", [("original", True), ("tool", False), ("correction", False)]
)
def test_thinking_uses_the_retained_correction_and_original_on_every_request(
    wire, monkeypatch, entry, other, is_mixed
):
    from unittest.mock import AsyncMock, Mock

    from langchain_core.documents import Document
    from langchain_core.messages import HumanMessage

    from agent.skills.base import SkillContext
    from core.prompts.domain_profile import get_active_profile
    from core.retrieval.evidence import documents_to_evidence

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    monkeypatch.setattr("langgraph.config.get_stream_writer", lambda: lambda event: None)
    monkeypatch.setattr(
        "documents.document_registry.get_document_registry",
        lambda: SimpleNamespace(visible_metadata=lambda metadata: [True] * len(metadata)),
    )
    identity = {
        "tool": {"tool_call_id": "t"},
        "correction": {"correction_id": "c2", "correction_standalone": True},
        "original": {},
    }[other]
    docs = [
        Document(
            page_content="原安排记录入场地点为西门。", metadata={"source": "安排.txt", **identity}
        ),
        Document(
            page_content="本次改在北门入场。",
            metadata={"source": "更正.txt", "correction_id": "c1", "correction_standalone": True},
        ),
    ]
    context = SkillContext(
        messages=[HumanMessage(content="这次在哪里入场？")],
        shared_state={
            "retrieval_evidence": documents_to_evidence(docs),
            "intent_confidence": 0.9,
            "max_rerank_prob": 0.9,
            "retrieval_diagnostics": {"state": "accept", "should_generate": True},
        },
    )
    wire.skill._grounding_faithfulness = Mock(return_value=None)
    wire.skill._agrounding_faithfulness = AsyncMock(return_value=None)
    if entry == "retry":
        wire.mode = "reject"
    result = (
        asyncio.run(wire.skill.aexecute(context))
        if entry == "stream"
        else wire.skill.execute(context)
    )
    assert result.status.value == "success"
    assert len(wire.seen) == (2 if entry == "retry" else 1)
    rule = get_active_profile().prompts["personal_correction_rules"]
    assert all((rule in request["messages"][-1]["content"]) is is_mixed for request in wire.seen)
