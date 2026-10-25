"""Single-call answer instructions and rereading remain independent opt-ins."""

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
    query, evidence = "Compare A and B.", "unique evidence"
    system, human = prompt.format_messages(question=query, context=evidence)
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
