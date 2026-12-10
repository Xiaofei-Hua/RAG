"""Verify the rendered prompt and actual structured grading chain."""

import asyncio
import json
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import httpx
import pytest
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from agent.skills.base import SkillContext, SkillStatus
from agent.skills.grade.skill import GradeSkill, GradeSkillConfig
from core.prompts.domain_profile import DomainProfile, load_domain_profile


def test_profile_default_inheritance_and_explicit_override():
    inherited = DomainProfile.from_dict({"name": "custom"})
    assert (
        inherited.prompts["grade_system"] == load_domain_profile("general").prompts["grade_system"]
    )
    overridden = DomainProfile.from_dict({"prompts": {"grade_system": "自定义字段约定"}})
    assert overridden.prompts["grade_system"] == "自定义字段约定"


@pytest.mark.parametrize("name", ["aviation_phm"])
def test_grade_render_matches_golden(name):
    profile = load_domain_profile(name)
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", profile.prompts["grade_system"]),
            ("human", profile.prompts["grade_human"]),
        ]
    )
    assert prompt.input_variables == ["context", "question"]
    messages = prompt.format_messages(context="维护周期为17天。", question="维护周期是多少？")
    golden = Path(__file__).parents[1] / f"fixtures/{name}_grade_prompt.json"
    assert [{"role": m.type, "content": m.content} for m in messages] == json.loads(
        golden.read_text()
    )


@pytest.mark.parametrize("async_mode", [False, True])
@pytest.mark.parametrize(
    "content,relevant",
    [
        ('{"binary_score":"yes"}', True),
        ('{"binary_score":"no"}', False),
        ('{"relevance":"yes"}', True),
        ('{"result":"yes"}', None),
        ("{}", None),
    ],
)
def test_real_grade_chain_routes_schema_results(content, relevant, async_mode):
    captured = []

    def upstream(request):
        captured.append(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "id": "fixture",
                "created": 1,
                "model": "fixture",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": content},
                    }
                ],
            },
        )

    import models.llm_models as models

    actual_ollama = getattr(models, "_OllamaChatOpenAI", ChatOpenAI)
    profile = load_domain_profile("general")
    transport = httpx.MockTransport(upstream)
    ac = httpx.AsyncClient(transport=transport)
    with httpx.Client(transport=transport) as client:
        llm = actual_ollama(
            model="fixture",
            api_key="fixture",
            base_url="http://fixture.invalid/v1",
            max_tokens=8192,
            http_client=client,
            http_async_client=ac,
            cache=False,
        )
        skill = GradeSkill(
            llm=llm,
            config=GradeSkillConfig(
                grade_system_prompt=profile.prompts["grade_system"],
                grade_human_prompt=profile.prompts["grade_human"],
                max_retries=0,
            ),
        )
        context = SkillContext(
            messages=[
                HumanMessage("维护周期？"),
                ToolMessage("维护周期17天。", tool_call_id="fixture"),
            ]
        )
        try:
            result = asyncio.run(skill.aexecute(context)) if async_mode else skill.execute(context)
        finally:
            asyncio.run(ac.aclose())
    assert len(captured) == 1
    assert captured[0]["response_format"] == {"type": "json_object"}
    assert captured[0].get("max_tokens") == 8192
    assert "max_completion_tokens" not in captured[0]
    assert '"binary_score":"yes"' in captured[0]["messages"][0]["content"].replace(" ", "")
    assert result.status is (SkillStatus.PARTIAL if relevant is None else SkillStatus.SUCCESS)
    assert result.metadata["degraded"] is (relevant is None)
    assert result.next_action == ("generate" if relevant else "rewrite")
    assert result.metadata["is_relevant"] is relevant
    assert not result.messages and not result.state_updates


@pytest.mark.parametrize("async_mode", [False, True])
def test_grade_exceptions_keep_unknown_verdict(monkeypatch, async_mode):
    skill = GradeSkill(config=GradeSkillConfig(max_retries=0))
    skill._chain = Mock()
    skill._chain.invoke.side_effect = RuntimeError("unavailable")
    skill._chain.ainvoke = AsyncMock(side_effect=RuntimeError("unavailable"))
    context = SkillContext(
        messages=[HumanMessage("问题"), ToolMessage("文档", tool_call_id="fixture")]
    )
    result = asyncio.run(skill.aexecute(context)) if async_mode else skill.execute(context)
    assert result.next_action == "rewrite"
    assert result.metadata["is_relevant"] is None and result.metadata["degraded"]
    assert "score" not in result.metadata
    monkeypatch.setattr(skill, "_extract_inputs", Mock(side_effect=RuntimeError("unavailable")))
    result = asyncio.run(skill.aexecute(context)) if async_mode else skill.execute(context)
    assert result.status is SkillStatus.PARTIAL
    assert result.next_action == "rewrite"
    assert "score" not in result.metadata
