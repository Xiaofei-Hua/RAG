"""Single-call answer instructions and rereading remain independent opt-ins."""

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.prompts.domain_profile import DomainProfile


@pytest.mark.parametrize(
    "citation,contract,reread",
    [
        (False, True, False),
        (False, False, True),
        (False, True, True),
        (True, True, False),
        (True, False, True),
        (True, True, True),
    ],
)
def test_candidate_prompt_golden(monkeypatch, citation, contract, reread):
    import core.fast_mode as fast

    profile = DomainProfile.general()
    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/fast_answer_contract.json").read_text()
    )
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    for flag, enabled in (
        ("FAST_CITATION_PROMPT_ENABLED", citation),
        ("FAST_ANSWER_CONTRACT_ENABLED", contract),
        ("FAST_QUERY_REREAD_ENABLED", reread),
    ):
        monkeypatch.setenv(flag, str(enabled).lower())
    prompt, applied = fast._get_prompt(SimpleNamespace())
    query = "比较甲设备和乙设备的额定压力。"
    evidence = "甲设备额定压力为12 MPa。乙设备额定压力为9 MPa。"
    system, human = prompt.invoke({"question": query, "context": evidence}).to_messages()
    expected = profile.prompts["generate_system"]
    if citation:
        expected += "\n\n" + profile.prompts["fast_citation_rules"]
    if contract:
        expected += "\n\n" + golden["contract"]
    assert system.content == expected
    expected_human = (
        profile.prompts["generate_human"].format(question=query, context=evidence).rstrip()
    )
    if reread:
        expected_human += "\n\n" + golden["reread"].format(question=query)
    assert human.content == expected_human + "\n\n/no_think"
    assert human.content.count(evidence) == 1
    assert human.content.count(query) == 1 + reread
    assert applied is citation


@pytest.mark.parametrize(
    "key,flag",
    [
        ("fast_answer_contract", "FAST_ANSWER_CONTRACT_ENABLED"),
        ("fast_query_reread", "FAST_QUERY_REREAD_ENABLED"),
        ("fast_evidence_led_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
        ("fast_evidence_comparison_rules", "FAST_EVIDENCE_LED_ANSWER_ENABLED"),
    ],
)
@pytest.mark.parametrize("value", [None, "", "{unavailable}", "{question:broken}"])
def test_candidate_template_failure_keeps_legacy(monkeypatch, key, flag, value):
    import core.fast_mode as fast

    profile = DomainProfile.general()
    profile.prompts[key] = value
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "true")
    monkeypatch.setenv(flag, "true")
    assert fast._get_prompt(SimpleNamespace()) == (fast._stream_prompt, False)


@pytest.mark.parametrize(
    "question,context,expected",
    [
        ("比较甲和乙的额定压力。", "甲额定压力为12 MPa。乙额定压力为9 MPa。", True),
        ("比较甲和乙的额定压力，数值是否相同？", "甲额定压力12 MPa。乙额定压力9 MPa。", True),
        ("比较甲和乙的额定压力，能说明相同条件下谁更高吗？", "甲额定压力12。乙额定压力9。", False),
        ("比较甲和乙的额定压力。", "甲额定压力12。乙额定压力说明。质量9。", False),
        ("比较甲和乙的额定压力。", "甲额定压力12。乙未提供额定压力。质量9。", False),
        ("比较甲和乙的额定压力。", "甲额定压力12。乙额定压力未记录，9次测试。", False),
        ("比较甲和乙的满载效率。", "甲满载功率500 W以及轻载效率93%。乙满载效率91%。", False),
        ("比较甲和乙的额定压力。", "甲额定压力12。乙参考甲的额定压力12。", False),
        ("比较甲和乙的额定压力。", "甲额定压力12。丙额定压力9。", False),
        ("甲额定压力？", "甲额定压力12。乙额定压力9。", False),
        (
            "Compare the rated storage capacities of A and B.",
            "A rated storage capacity is 64 GB. B rated storage capacity is 96 GB.",
            True,
        ),
        (
            "Compare the rated storage capacities of A and B, under the same conditions.",
            "A rated storage capacity is 64 GB. B rated storage capacity is 96 GB.",
            False,
        ),
    ],
)
def test_condition_guidance_requires_attributed_values(question, context, expected):
    from core.retrieval.comparison import condition_guidance_needed

    assert condition_guidance_needed(question, context) is expected


@pytest.mark.parametrize("asynchronous", [False, True])
def test_cached_prompt_renders_current_request_and_preserves_exact_fallback(
    monkeypatch, asynchronous
):
    import core.fast_mode as fast

    for name in ("FAST_CITATION_PROMPT_ENABLED", "FAST_QUERY_REREAD_ENABLED"):
        monkeypatch.setenv(name, "true")
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "false")
    baseline, _ = fast._get_prompt(SimpleNamespace())
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "true")
    candidate, _ = fast._get_prompt(SimpleNamespace())
    values = [
        {"question": "比较甲和乙的额定压力。", "context": "甲额定压力12。乙额定压力9。"},
        {"question": "甲额定压力？", "context": "甲额定压力12。"},
        {"question": "比较甲和乙的额定压力。", "context": "甲额定压力12。乙未提供额定压力。"},
    ]
    if asynchronous:

        async def collect():
            return await asyncio.gather(*(candidate.ainvoke(item) for item in values * 2))

        outputs = asyncio.run(collect())
    else:
        outputs = [candidate.invoke(item) for item in values * 2]
    for index, output in enumerate(outputs):
        original = baseline.invoke(values[index % 3]).to_messages()
        if index % 3:
            assert output.to_messages() == original
        else:
            assert output.to_messages()[0].content.endswith(
                DomainProfile.general().prompts["fast_answer_contract"]
            )
            assert output.to_messages()[1] == original[1]

    def unavailable(*args):
        raise ValueError("tokenizer unavailable")

    monkeypatch.setattr("core.retrieval.comparison.condition_guidance_needed", unavailable)
    assert candidate.invoke(values[0]).to_messages() == baseline.invoke(values[0]).to_messages()


def test_generation_chain_cache_keeps_request_selection(monkeypatch):
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda

    import core.fast_mode as fast

    for flag in (
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_QUERY_REREAD_ENABLED",
        "FAST_ANSWER_CONTRACT_ENABLED",
    ):
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "false")
    monkeypatch.setattr(fast, "_chain", None)
    llm = RunnableLambda(lambda value: AIMessage(content=value.to_messages()[0].content))
    chain = fast._get_chain(llm)
    assert fast._get_chain(llm) is chain
    values = [
        {"question": "比较甲和乙的额定压力。", "context": "甲额定压力12。乙额定压力9。"},
        {"question": "甲额定压力？", "context": "甲额定压力12。"},
    ]
    reminder = DomainProfile.general().prompts["fast_answer_contract"]
    assert [reminder in chain.invoke(value) for value in values * 2] == [True, False] * 2

    async def collect():
        return await asyncio.gather(*(chain.ainvoke(value) for value in values * 2))

    assert [reminder in value for value in asyncio.run(collect())] == [True, False] * 2


@pytest.mark.parametrize("reread", [False, True])
def test_evidence_led_prompt_golden_and_off_preserves_input(monkeypatch, reread):
    import core.fast_mode as fast

    profile = DomainProfile.general()
    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/fast_evidence_led_prompt.json").read_text()
    )
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    monkeypatch.setenv("FAST_CITATION_PROMPT_ENABLED", "true")
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "false")
    monkeypatch.setenv("FAST_QUERY_REREAD_ENABLED", str(reread).lower())
    monkeypatch.delenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", raising=False)
    values = {
        "question": "Compare the rated pressures of A and B.",
        "context": "A 9 MPa. B 12 MPa.",
    }
    baseline, _ = fast._get_prompt(SimpleNamespace())
    old = baseline.invoke(values).to_messages()
    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", "true")
    candidate, applied = fast._get_prompt(SimpleNamespace())
    current = candidate.invoke(values).to_messages()
    assert profile.prompts["fast_evidence_led_rules"] == golden["rules"]
    assert applied is True and current[0] == old[0]
    assert current[1].content == old[1].content.removesuffix("\n\n/no_think") + (
        "\n\n"
        + golden["rules"].format(
            fast_response_language="英语", fast_comparison_guidance=golden["comparison_rules"]
        )
        + "\n\n/no_think"
    )
    assert current[1].content.count(values["context"]) == 1
    assert current[1].content.count(values["question"]) == 1 + reread
    monkeypatch.setenv("FAST_EVIDENCE_LED_ANSWER_ENABLED", "false")
    disabled, _ = fast._get_prompt(SimpleNamespace())
    assert disabled.invoke(values).to_messages() == old


def test_cached_evidence_chain_keeps_language_request_scoped(monkeypatch):
    from langchain_core.messages import AIMessage
    from langchain_core.runnables import RunnableLambda

    import core.fast_mode as fast

    for flag in (
        "FAST_CITATION_PROMPT_ENABLED",
        "FAST_QUERY_REREAD_ENABLED",
        "FAST_EVIDENCE_LED_ANSWER_ENABLED",
    ):
        monkeypatch.setenv(flag, "true")
    monkeypatch.setenv("FAST_ANSWER_CONTRACT_ENABLED", "false")
    monkeypatch.setenv("FAST_LLM_NO_THINK_ENABLED", "false")
    monkeypatch.setattr(fast, "_chain", None)
    model = RunnableLambda(lambda value: AIMessage(content=value.to_messages()[1].content))
    chain = fast._get_chain(model)
    questions = [
        "Compare the voltages of A and B.",
        "请用中文回答。What is the voltage?",
        "What is the voltage? Reply in French.",
    ]
    values = [{"question": q, "context": "原文证据"} for q in questions]
    targets = ["英语", "中文", "原问题明确指定的语言；未指定时用原问题的主要语言"]
    sequential = [chain.invoke(value) for value in values * 2]

    async def collect():
        return await asyncio.gather(*(chain.ainvoke(value) for value in values * 2))

    for output, target in zip(sequential + asyncio.run(collect()), targets * 4, strict=True):
        assert f"正文语言：{target}。" in output
    reminder = DomainProfile.general().prompts["fast_evidence_comparison_rules"]
    assert [reminder in output for output in sequential] == [True, False, False] * 2
    assert [reminder in output for output in asyncio.run(collect())] == [True, False, False] * 2

    def unavailable(question):
        raise ValueError("language parser unavailable")

    monkeypatch.setattr("core.prompts.answer_language.answer_language_hint", unavailable)
    assert targets[2] in chain.invoke(values[0])

    monkeypatch.setattr("core.prompts.answer_task.comparison_instruction_applicable", unavailable)
    fallback = chain.invoke(values[0])
    assert reminder not in fallback and targets[2] in fallback
    assert fallback.count(questions[0]) == 2
