import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda


@pytest.fixture
def citation_profile(monkeypatch):
    from core.prompts.domain_profile import DomainProfile

    profile = DomainProfile.general()
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "true")
    return profile


def test_fast_citation_prompt_golden(citation_profile):
    import core.fast_mode as fast

    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/fast_citation_prompt.json").read_text()
    )
    prompt, applied = fast._get_prompt(SimpleNamespace())
    messages = prompt.format_messages(question=golden["question"], context=golden["context"])
    assert applied is True
    assert citation_profile.prompts["fast_citation_rules"] == golden["rules"]
    assert (
        messages[0].content
        == citation_profile.prompts["generate_system"] + "\n\n" + golden["rules"]
    )
    assert messages[1].content == golden["human"]


@pytest.mark.parametrize(
    "rules", [None, "", "   ", 3, "依据{missing_variable}回答", "依据{question:broken}回答"]
)
def test_unusable_citation_rules_preserve_legacy_prompt(citation_profile, rules):
    import core.fast_mode as fast

    citation_profile.prompts["fast_citation_rules"] = rules
    prompt, applied = fast._get_prompt(SimpleNamespace())
    assert prompt is fast._stream_prompt
    assert applied is False


def test_citation_prompt_disabled_or_construction_failed(citation_profile, monkeypatch):
    import core.fast_mode as fast

    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "false")
    assert fast._get_prompt(SimpleNamespace()) == (fast._stream_prompt, False)
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "true")

    def unavailable(*args, **kwargs):
        raise ValueError("template unavailable")

    monkeypatch.setattr(fast.ChatPromptTemplate, "from_messages", unavailable)
    assert fast._get_prompt(SimpleNamespace()) == (fast._stream_prompt, False)


@pytest.mark.parametrize("mode", ["sync", "async", "stream"])
@pytest.mark.parametrize(
    "answer_contract,comparison,evidence_led",
    [
        (False, False, False),
        (True, False, False),
        (True, True, False),
        (False, False, True),
        (False, True, True),
    ],
)
def test_fast_citation_rules_reach_all_generation_entries(
    citation_profile, monkeypatch, mode, answer_contract, comparison, evidence_led
):
    import core.fast_mode as fast
    from core import request_budget as work

    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", str(evidence_led).lower())
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", str(answer_contract).lower())
    monkeypatch.setenv("FAST_QUERY_REREAD_ENABLED", str(answer_contract).lower())
    seen = []
    budgets = []
    documents = [
        Document(page_content="其他设备压力2.4 MPa。", metadata={"source": "other.txt"}),
        Document(page_content="本设备未提供采购价格。", metadata={"source": "manual.txt"}),
    ]

    if comparison:
        documents = [
            Document(
                page_content="青岚模块额定电压24 V。白沙模块额定电压12 V。",
                metadata={"source": "compare.txt"},
            )
        ]

    def generate(prompt):
        seen.append(prompt.to_messages())
        budgets.append(work.current_budget())
        return AIMessage(
            content="青岚模块额定电压24 V高于白沙模块12 V。[证据1]。电话18512345678。"
            if comparison
            else "本设备资料未提供采购价格。引用：[证据2]。电话18512345678。"
        )

    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "false")
    monkeypatch.setattr("models.llm_models.get_llm", lambda: RunnableLambda(generate))
    monkeypatch.setattr(fast, "_chain", None)
    monkeypatch.setattr(fast, "_retrieve_sync", lambda *args, **kwargs: (documents, None))
    monkeypatch.setattr(fast, "_retrieve_async", AsyncMock(return_value=(documents, None)))
    monkeypatch.setattr(
        fast, "_prepare_documents", lambda docs, query: (fast._format_context(docs), docs, None)
    )
    query = "比较青岚模块和白沙模块的额定电压。" if comparison else "本设备采购价格是多少？"
    assert work.current_budget() is None
    if mode == "sync":
        result = fast.fast_generate(query)
        answer, validation = result.answer, result.answer_validation
        cost = result.request_cost
    elif mode == "async":
        result = asyncio.run(fast.fast_generate_async(query))
        answer, validation = result.answer, result.answer_validation
        cost = result.request_cost
    else:

        async def collect():
            return [event async for event in fast.fast_generate_stream(query)]

        events = asyncio.run(collect())
        done = next(event for event in events if event["type"] == "done")
        answer, validation = done["full_response"], done["answer_validation"]
        cost = done["request_cost"]
        assert "".join(e["content"] for e in events if e["type"] == "token") == answer
    assert len(seen) == 1
    assert budgets[0] is not None and budgets[0].snapshot()["closed"] is True
    assert work.current_budget() is None
    assert cost["operations"]["generate"]["started"] == 1
    assert cost["first_checked_body_ms"] is not None
    assert citation_profile.prompts["fast_citation_rules"] in seen[0][0].content
    if answer_contract:
        assert (
            citation_profile.prompts["fast_answer_contract"] in seen[0][0].content
        ) is comparison
        assert seen[0][1].content.count(query) == 2
    if evidence_led:
        assert (
            citation_profile.prompts["fast_evidence_led_rules"].format(
                fast_response_language="原问题明确指定的语言；未指定时用原问题的主要语言",
                fast_comparison_guidance=(
                    citation_profile.prompts["fast_evidence_comparison_rules"] if comparison else ""
                ),
            )
            in seen[0][1].content
        )
    assert query in seen[0][1].content
    source = "[证据1] 来源=compare.txt" if comparison else "[证据2] 来源=manual.txt"
    assert source in seen[0][1].content
    assert ("[证据1]" if comparison else "[证据2]") in answer and "18512345678" not in answer
    assert validation["action"] != "escalate"
    assert validation["grounding"]["raw_score"] is None
    assert validation["grounding"]["judged"] == 0
    assert validation["grounding"]["degraded"] is True


@pytest.mark.parametrize(
    "answer,numbered,action",
    [
        ("引用：[证据1]", True, "allow"),
        ("引用：[证据2]", True, "allow"),
        ("引用：[证据3]", True, "escalate"),
        ("引用：[证据0]", True, "escalate"),
        ("引用：《证据1》", True, "escalate"),
        ("引用：[证据1》", True, "escalate"),
        ("引用：《manual.txt》", True, "allow"),
        ("引用：《missing.txt》", True, "escalate"),
        ("引用：[证据1]", False, "escalate"),
        ("引用：《manual.txt》", False, "allow"),
    ],
)
def test_numbered_citations_only_use_fast_evidence_sequence(answer, numbered, action):
    from agent.guardrails.output_guardrails import OutputGuardrail

    verdict = OutputGuardrail._check_source_references(
        answer, ["manual.txt", "other.txt"], numbered_evidence=numbered
    )
    assert verdict.action.value == action


def test_out_of_range_index_cannot_match_a_filename():
    from agent.guardrails.output_guardrails import OutputGuardrail

    verdict = OutputGuardrail._check_source_references(
        "引用：[证据9]", ["证据9.txt"], numbered_evidence=True
    )
    assert verdict.action.value == "escalate"


def test_citation_uses_original_text_without_formatting_private_metadata():
    from unittest.mock import MagicMock

    from core.fast_mode import _docs_to_sources

    doc = MagicMock(page_content="cited passage", metadata={"score": 0.25})
    doc.__str__.side_effect = AssertionError("unused document representation")
    found = _docs_to_sources([doc, "legacy passage"])
    assert [(item["content"], item["score"]) for item in found] == [
        ("cited passage", 0.25),
        ("legacy passage", None),
    ]
