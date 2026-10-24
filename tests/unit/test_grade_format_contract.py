"""Grade parsing preserves unavailable verdicts and the model output contract."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from langchain_core.messages import HumanMessage
from langchain_core.prompts import ChatPromptTemplate

from agent.context.state import Grade
from agent.skills.base import SkillContext, SkillResult, SkillStatus
from agent.skills.grade.skill import GradeSkill, GradeSkillConfig


def test_general_grade_prompt_golden():
    from core.prompts.domain_profile import DomainProfile

    prompts = DomainProfile.general().prompts
    prompt = ChatPromptTemplate.from_messages(
        [("system", prompts["grade_system"]), ("human", prompts["grade_human"])]
    )
    messages = prompt.format_messages(
        question="晨星泵价格是多少？", context="说明书没有提供采购价格。"
    )
    expected = json.loads(
        (Path(__file__).parents[1] / "fixtures/general_grade_prompt.json").read_text()
    )
    assert [message.content for message in messages] == expected


@pytest.mark.parametrize(
    "raw,expected",
    [
        (Grade.model_validate({"相关?": "yes"}), None),
        ({"相关?": "yes"}, None),
        ({"binary_score": "yes", "answer": "no"}, None),
        ({"binary_score": "maybe", "answer": "yes"}, None),
        ({"binary_score": 1}, None),
        ({"binary_score": ["yes"]}, None),
        ("yesterday", None),
        ("yes, but no", None),
        (Grade(binary_score="yes"), True),
        (Grade(answer="no"), False),
        ({"relevant": True}, True),
        ({"score": "not relevant"}, False),
        ('{"binary_score":"yes"}', True),
        ("no", False),
    ],
)
def test_grade_verdict_keeps_unknown(raw, expected):
    assert GradeSkill._parse_relevance(raw) is expected


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("provider_error", [False, True])
def test_grade_unavailable_is_partial_without_a_false_signal(asynchronous, provider_error):
    skill = GradeSkill(GradeSkillConfig(max_retries=0, retry_delay=0))
    value = Grade.model_validate({"相关?": "yes"})
    skill._chain = SimpleNamespace(
        invoke=Mock(return_value=value, side_effect=OSError("offline") if provider_error else None),
        ainvoke=AsyncMock(
            return_value=value, side_effect=OSError("offline") if provider_error else None
        ),
    )
    context = SkillContext(messages=[HumanMessage(content="八项参数")])
    result = asyncio.run(skill.aexecute(context)) if asynchronous else skill.execute(context)
    assert result.status is SkillStatus.PARTIAL
    assert result.next_action == "rewrite"
    assert result.metadata["is_relevant"] is None
    assert result.metadata["degraded"] is True


def test_unknown_grade_never_records_zero_quality():
    from agent.metrics.integration import create_quality_tracking_hook

    collector = Mock()
    hook = create_quality_tracking_hook(collector)
    hook("grade", SkillContext(messages=[]), SkillResult(metadata={"is_relevant": None}))
    collector.record_quality.assert_not_called()
