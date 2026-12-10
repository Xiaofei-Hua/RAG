"""Preserve real claims while excluding finite, purely structural headings."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from agent.eval.judge import split_claims
from agent.guardrails.grounding_guardrail import GroundingGuardrail

CASES = json.loads(
    (Path(__file__).parents[1] / "fixtures/grounding_structural_headings.json").read_text()
)["cases"]
FLAG = "GROUNDING_STRUCTURAL_HEADINGS_ENABLED"


def check(answer, *, asynchronous=False, available=True, contexts=None, max_claims=16):
    verdict = SimpleNamespace(supported=True)
    judge = SimpleNamespace(
        available=available,
        entail=MagicMock(return_value=verdict),
        aentail=AsyncMock(return_value=verdict),
    )
    guard = GroundingGuardrail(judge, max_claims=max_claims)
    contexts = ["原始证据"] if contexts is None else contexts
    if asynchronous:
        result = asyncio.run(guard.acheck(answer, contexts))
        calls = judge.aentail.call_args_list
    else:
        result = guard.check(answer, contexts)
        calls = judge.entail.call_args_list
    return result, [call.args[0] for call in calls]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_real_answers_keep_every_substantive_claim(monkeypatch, case, asynchronous, enabled):
    monkeypatch.setenv(FLAG, str(enabled).lower())
    result, claims = check(case["answer"], asynchronous=asynchronous)
    expected = case["retained_claims"] if enabled else case["old_claims"]
    assert claims == expected
    assert result.total == result.judged == len(expected)
    assert result.unknown == 0 and result.coverage == 1.0
    assert split_claims(case["answer"]) == case["old_claims"]


@pytest.mark.parametrize(
    "heading",
    [
        "### 回答：压力为1.8 MPa",
        "**结论：不能在潮湿环境运行**",
        "### Answer: only at 0 Pa",
        "**原文依据：[证据1]**",
        "### 晨星泵参数列表",
        "### 结论相反",
        "**Conclusion is unavailable**",
        "### 回答：：",
        "####### 回答",
        "**回答",
        "**1. 按记录比较：9小时更长**",
        "**2. 能否据此判断相同负载下的优劣：不能**",
        "基于提供的上下文，回答如下：0毫秒不是0秒",
        "**1. 按记录比较：[证据1]**",
        "**1.8 按记录比较**",
        "**3. 未知标题**",
    ],
)
def test_factual_unknown_and_malformed_headings_remain(monkeypatch, heading):
    monkeypatch.setenv(FLAG, "true")
    result, claims = check(heading)
    assert claims == split_claims(heading)
    assert result.total == result.judged == len(claims)


def test_default_keeps_original_claims(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    answer = "### 回答\n压力为1.8 MPa。"
    _, claims = check(answer)
    assert claims == split_claims(answer)


@pytest.mark.parametrize("asynchronous", [False, True])
def test_only_pure_labels_are_unknown_not_supported(monkeypatch, asynchronous):
    monkeypatch.setenv(FLAG, "true")
    answer = "# 原文依据\n** 回答： **\n###### 结论:\n**eVidence**\n### ANSWER\n**Conclusion:**"
    answer += (
        "\n基于提供的上下文，回答如下：\n根据提供的上下文，回答如下："
        "\n**1. 按记录比较：**\n## 2、 能否据此判断相同负载下的优劣："
        "\n**3) 结论**"
    )
    result, claims = check(answer, asynchronous=asynchronous)
    assert claims == []
    assert result.total == result.judged == result.supported == result.unknown == 0
    assert result.faithfulness is result.coverage is None
    assert result.degraded and result.reason == "no_verifiable_claims"


@pytest.mark.parametrize("available,contexts", [(False, ["证据"]), (True, [])])
def test_unavailable_counts_the_same_retained_claims(monkeypatch, available, contexts):
    monkeypatch.setenv(FLAG, "true")
    result, claims = check(
        "### 回答\n压力1.8 MPa。温度20℃。", available=available, contexts=contexts
    )
    assert not claims
    assert result.total == result.unknown == 2 and result.judged == 0
    assert result.faithfulness is None and result.degraded


def test_filter_failure_returns_to_original_split(monkeypatch):
    import agent.guardrails.grounding_guardrail as module

    monkeypatch.setenv(FLAG, "true")
    monkeypatch.setattr(
        module, "_strip_structural_headings", MagicMock(side_effect=ValueError("test failure"))
    )
    answer = "### 回答\n压力为1.8 MPa。"
    result, claims = check(answer)
    assert claims == split_claims(answer)
    assert result.total == result.judged == 2


def test_remaining_work_still_obeys_claim_limit(monkeypatch):
    monkeypatch.setenv(FLAG, "true")
    result, claims = check("### 回答\n压力1.8 MPa。温度20℃。", max_claims=1)
    assert claims == ["压力1.8 MPa"]
    assert result.total == 2 and result.judged == result.unknown == 1
    assert result.coverage == 0.5 and result.degraded
