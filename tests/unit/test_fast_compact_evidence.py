"""Compact evidence instructions retain the complete answer and local fallback."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.prompts.domain_profile import DomainProfile


@pytest.mark.parametrize("evidence_led", [False, True])
@pytest.mark.parametrize("candidate", ["valid", None, "", "{unknown}", "{question:bad}"])
def test_compact_template_golden_and_local_fallback(monkeypatch, evidence_led, candidate):
    import core.fast_mode as fast

    profile = DomainProfile.general()
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    for flag in ["FAST_CITATION_PROMPT_ENABLED", "FAST_QUERY_REREAD_ENABLED"]:
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", str(evidence_led).lower())
    monkeypatch.delenv("FAST_COMPACT_EVIDENCE_ENABLED", raising=False)
    values = {"question": "How long does the logger run?", "context": "未提供运行时长。"}
    baseline, _ = fast._get_prompt(SimpleNamespace())
    before = baseline.invoke(values).to_messages()
    monkeypatch.setenv("FAST_COMPACT_EVIDENCE_ENABLED", "true")
    if candidate != "valid":
        profile.prompts["fast_compact_evidence_rules"] = candidate
    selected, applied = fast._get_prompt(SimpleNamespace())
    after = selected.invoke(values).to_messages()
    assert applied is True
    if candidate == "valid" and evidence_led:
        golden = json.loads(
            (Path(__file__).parents[1] / "fixtures/fast_compact_evidence.json").read_text()
        )
        assert profile.prompts["fast_compact_evidence_rules"] == golden["rules"]
        assert (
            golden["rules"].format(fast_comparison_guidance="", fast_response_language="英语")
            in after[1].content
        )
        assert after[0] == before[0]
        assert "先列出回答原问题" not in after[1].content
        assert after[1].content.count(values["question"]) == 2
        assert after[1].content.count(values["context"]) == 1
    else:
        assert after == before


def test_numeric_data_markers_are_not_public_instructions():
    rules = DomainProfile.general().prompts["fast_numeric_comparison_rules"]
    assert "不要输出内部字段名或数据定界符" in rules


def test_personal_writeup_distinguishes_approved_edit_from_original(monkeypatch):
    from langchain_core.documents import Document

    import core.fast_mode as fast

    for flag in ["FAST_EVIDENCE_LED_ANSWER_ENABLED", "PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED"]:
        monkeypatch.setenv(flag, "true")
    prompt, _ = fast._get_prompt(None)
    question = "原订的交接地点在哪里？"
    original = Document(page_content="原件写西台", metadata={"source": "当班记录.txt"})
    change = Document(
        page_content="本月改东台",
        metadata={"source": "correction:example@1", "correction_id": "example"},
    )

    def render(documents):
        values = fast._prompt_values(question, "已保留的编号证据", documents)
        assert values["question"] == question
        return prompt.invoke(values).messages[-1].content

    mixed = render([change, original])
    assert all(fragment in mixed for fragment in ("原件记载", "更正值", "适用范围"))
    assert "若只看到一方" in mixed
    assert "若只看到一方" not in render([original])
    assert "若只看到一方" not in render([change])
    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "false")
    prompt, _ = fast._get_prompt(None)
    assert "若只看到一方" not in render([original, change])
