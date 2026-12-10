"""Exercise the installed JSON parser before hot-path grade interpretation."""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_openai import ChatOpenAI

from agent.skills.grade.skill import GradeSkill, GradeSkillConfig


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("alias", ["score", "relevant", "relevance"])
@pytest.mark.parametrize("case", ["only", "conflicting", "invalid"])
def test_model_json_aliases_survive_before_verdict(monkeypatch, asynchronous, alias, case):
    raw = {alias: "yes"}
    if case != "only":
        raw = {"binary_score": "yes", alias: "no" if case == "conflicting" else "maybe"}

    def generate(*_args, **_kwargs):
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=json.dumps(raw)))])

    async def agenerate(*args, **kwargs):
        return generate(*args, **kwargs)

    monkeypatch.setattr(ChatOpenAI, "_generate", generate)
    monkeypatch.setattr(ChatOpenAI, "_agenerate", agenerate)
    skill = GradeSkill(
        GradeSkillConfig(max_retries=0), llm=ChatOpenAI(model="test", api_key="test", cache=False)
    )
    result = (
        asyncio.run(skill._agrade("压力？", "压力为99 MPa"))
        if asynchronous
        else skill._grade("压力？", "压力为99 MPa")
    )
    assert result is (True if case == "only" else None)
