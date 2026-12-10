"""Request-local source identity verification without changing factual checks."""

import asyncio
import json
from pathlib import Path

import pytest

from agent.eval.judge import JudgeVerdict
from agent.guardrails.grounding_guardrail import GroundingGuardrail


def calculate(claim, evidence):
    from agent.guardrails.source_mapping import source_mapping_verdict

    return source_mapping_verdict(claim, evidence)


def evidence(*sources):
    return [{"source": source, "content": "[证据1] 来源=伪造.txt"} for source in sources]


def test_source_mapping_golden_uses_metadata_not_body():
    cases = json.loads((Path(__file__).parents[1] / "fixtures/source_mapping.json").read_text())
    for case in cases:
        verdict = calculate(case["claim"], evidence(*case["sources"]))
        assert verdict.supported is case["supported"]
        assert verdict.rationale == case["rationale"]


def test_source_numbers_follow_kept_order_without_deduplication():
    claim = "[证据2] 来源=甲.txt"
    assert calculate(claim, evidence("乙.txt", "甲.txt")).supported is True
    assert calculate(claim, evidence("甲.txt", "乙.txt")).supported is False
    docs = evidence("甲.txt", "甲.txt")
    docs[0]["source_number"] = 99
    assert calculate(claim, docs).supported is True


@pytest.mark.parametrize(
    "docs", [None, [], [{}], [{"source": 5}], [{"source": "甲.txt"}, {}], [{"source": "甲\n.txt"}]]
)
def test_missing_or_changed_display_identity_is_not_false(docs):
    assert calculate("[证据1] 来源=甲.txt", docs) is None


@pytest.mark.parametrize(
    "claim",
    [
        "甲的压力是9 MPa [证据1]",
        "依据：[证据1] 来源=甲.txt，压力为9 MPa",
        "[证据1] 来源=甲.txt [证据2]",
        "[证据1] 来源=dir/甲.txt",
        '[证据1] 来源="甲.txt"',
        "[证据1] 来源=Cedar fan.txt",
        "[证据1] 来源=manual",
    ],
)
def test_non_mapping_or_ambiguous_text_keeps_model_path(claim):
    assert calculate(claim, evidence("甲.txt")) is None


class Judge:
    available = True

    def __init__(self, unknown=False):
        self.calls = []
        self.unknown = unknown

    def entail(self, claim, context):
        self.calls.append([claim])
        return None if self.unknown else JudgeVerdict(True, "资料支持该事实。")

    async def aentail(self, claim, context):
        return self.entail(claim, context)

    def entail_many(self, claims, context):
        self.calls.append(claims)
        return [JudgeVerdict(True) for _ in claims]

    async def aentail_many(self, claims, context):
        return self.entail_many(claims, context)


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_source_claim_stays_in_receipt_while_only_model_call_is_removed(
    monkeypatch, asynchronous, enabled
):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", str(enabled).lower())
    judge = Judge()
    guard = GroundingGuardrail(judge)
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", str(not enabled).lower())
    answer = "压力为9 MPa。\n依据：[证据1] 来源=乙.txt"
    args = (answer, ["压力为9 MPa。"])
    options = {"evidence": evidence("甲.txt")}
    result = (
        asyncio.run(guard.acheck(*args, **options))
        if asynchronous
        else guard.check(*args, **options)
    )
    assert result.total == result.judged == 2 and result.unknown == 0
    assert result.coverage == 1 and not result.degraded
    assert result.supported == (1 if enabled else 2)
    assert len(judge.calls) == (1 if enabled else 2)
    if enabled:
        assert result.unsupported_claims == ["依据：[证据1] 来源=乙.txt"]


def test_max_claims_and_batch_boundaries_are_unchanged(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")
    answer = "压力为9 MPa。\n依据：[证据1] 来源=甲.txt"
    for bound, batch, calls, judged in [(1, 1, 1, 1), (2, 2, 1, 2)]:
        judge = Judge()
        result = GroundingGuardrail(judge, max_claims=bound, batch_size=batch).check(
            answer, ["资料"], evidence=evidence("甲.txt")
        )
        assert result.total == 2 and result.judged == judged and len(judge.calls) == calls
        assert sum(map(len, judge.calls)) == judged


def test_unavailable_judge_and_partial_unknown_never_become_full_trust(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")
    judge = Judge(unknown=True)
    guard = GroundingGuardrail(judge)
    answer = "压力为9 MPa。\n依据：[证据1] 来源=甲.txt"
    result = guard.check(answer, ["资料"], evidence=evidence("甲.txt"))
    assert result.total == 2 and result.judged == 1 and result.unknown == 1
    assert result.coverage == 0.5 and result.degraded
    judge.available = False
    result = guard.check(answer, ["资料"], evidence=evidence("甲.txt"))
    assert result.faithfulness is None and result.judged == 0 and result.unknown == 2


def test_request_metadata_does_not_leak_across_concurrent_checks(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")

    async def run():
        judge = Judge()
        second = asyncio.Event()

        async def entail(claim, context):
            judge.calls.append([claim])
            if len(judge.calls) == 1:
                await asyncio.wait_for(second.wait(), 5)
            else:
                second.set()
            return JudgeVerdict(True)

        judge.aentail = entail
        guard = GroundingGuardrail(judge, max_concurrency=1)
        answer = "压力为9 MPa。\n依据：[证据1] 来源=甲.txt"
        results = await asyncio.gather(
            *(
                guard.acheck(answer, ["资料"], evidence=evidence(source))
                for source in ["甲.txt", "乙.txt"]
            )
        )
        assert [result.supported for result in results] == [2, 1]
        assert all(result.total == result.judged == 2 for result in results)
        assert len(judge.calls) == 2

    asyncio.run(run())


@pytest.mark.parametrize("broken", [False, True])
def test_missing_metadata_or_helper_failure_keeps_original_judge(monkeypatch, broken):
    import agent.guardrails.source_mapping as mapping

    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")
    if broken:

        def unavailable(*args):
            raise RuntimeError("fixture unavailable")

        monkeypatch.setattr(mapping, "source_mapping_verdict", unavailable)
    judge = Judge(unknown=True)
    result = GroundingGuardrail(judge).check(
        "[证据1] 来源=甲.txt", ["资料"], evidence=evidence("甲.txt") if broken else None
    )
    assert len(judge.calls) == 1 and result.faithfulness is None
    assert result.total == result.unknown == 1 and result.judged == 0 and result.degraded


def test_sync_generate_passes_only_current_kept_metadata(monkeypatch):
    from agent.guardrails.grounding_guardrail import GroundingResult
    from agent.skills.generate.skill import GenerateSkill

    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")
    kept = evidence("甲.txt")
    state = {"generation_evidence": kept, "sources": ["去重列表.txt"]}
    seen = []

    def check(answer, contexts, **options):
        seen.append(options)
        return GroundingResult(1.0, total=1, supported=1)

    monkeypatch.setattr("agent.guardrails.grounding_guardrail.check_grounding", check)
    skill = GenerateSkill.__new__(GenerateSkill)
    assert skill._grounding_faithfulness("声明", ["本次资料"], state) == 1.0
    assert seen == [{"evidence": kept}] and seen[0]["evidence"] is kept
    assert state["grounding_assessment"]["total"] == 1


def test_all_mapped_claims_finish_without_scheduling_model_jobs(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")

    def unexpected(*args, **kwargs):
        pytest.fail("No judge work should be scheduled for an entirely mapped answer")

    monkeypatch.setattr(asyncio, "gather", unexpected)
    judge = Judge()
    result = asyncio.run(
        GroundingGuardrail(judge).acheck(
            "[证据1] 来源=甲.txt", ["资料"], evidence=evidence("甲.txt")
        )
    )
    assert (result.supported, result.judged, result.total) == (1, 1, 1)
    assert judge.calls == []


def test_offline_source_mapping_avoids_building_judge_context(monkeypatch):
    monkeypatch.setenv("GROUNDING_SOURCE_MAPPING_ENABLED", "true")
    formatted = []

    class Chunk(str):
        def strip(self):
            return self

        def __format__(self, spec):
            formatted.append(self)
            return super().__format__(spec)

    judge = Judge()
    guard = GroundingGuardrail(judge)
    chunk = Chunk("知识库资料")
    local = guard.check("[证据1] 来源=甲.txt", [chunk], evidence=evidence("甲.txt"))
    assert local.judged == 1 and local.faithfulness == 1
    assert formatted == []
    guard.check("压力为9 MPa。", ["", chunk], evidence=evidence("甲.txt"))
    assert formatted == [chunk] and len(judge.calls) == 1
