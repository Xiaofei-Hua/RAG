"""Facet coverage must survive scoped retrieval and final evidence selection."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage

from core.retrieval.planner import RetrievalPlanner
from core.retrieval.workflow import RetrievalWorkflow


def test_comparison_presentation_tail_golden(monkeypatch):
    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    cases = json.loads((Path(__file__).parents[1] / "fixtures/comparison_facets.json").read_text())
    for case in cases:
        assert list(RetrievalPlanner().plan(case["query"]).facets) == case["facets"]


@pytest.mark.parametrize("missing_second", [False, True])
@pytest.mark.parametrize("typed", [False, True])
def test_comparison_delivery_request_is_not_missing_evidence(monkeypatch, missing_second, typed):
    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", str(typed))

    class Retriever:
        def retrieve(self, query, **kwargs):
            if query == ("晨星泵 额定压力" if typed else "晨星泵"):
                return [
                    Document(
                        page_content="晨星泵额定压力1.8 MPa", metadata={"rerank_probability": 0.95}
                    )
                ]
            if query == ("暮云泵 额定压力" if typed else "暮云泵的额定压力") and not missing_second:
                return [
                    Document(
                        page_content="暮云泵额定压力2.4 MPa", metadata={"rerank_probability": 0.95}
                    )
                ]
            return []

    result = RetrievalWorkflow(retriever=Retriever()).retrieve(
        "比较晨星泵和暮云泵的额定压力，并分别给出数值。", include_corrections=False
    )
    assert result.should_generate is not missing_second
    assert len(result.diagnostics["facet_coverage"]["required"]) == 2


def workflow_for(scores=(0.95, 0.95), *, same_child=False, long_second=False):
    plan = replace(RetrievalPlanner().plan("普通问题"), facets=("方面甲", "方面乙"), retry_budget=0)

    class Retriever:
        def retrieve(self, query, **_kwargs):
            index = plan.facets.index(query)
            text = "共同证据正文" if same_child else f"{query}的证据正文"
            if index == 1 and long_second:
                text += "长内容" * 900
            return [
                Document(
                    page_content=text,
                    metadata={
                        "source": "manual",
                        "chunk_id": "same" if same_child else str(index),
                        "rerank_probability": scores[index],
                        "matched_facets": ["缓存中的无关方面"],
                    },
                )
            ]

        async def aretrieve(self, query, **kwargs):
            return self.retrieve(query, **kwargs)

    return RetrievalWorkflow(
        retriever=Retriever(), planner=SimpleNamespace(plan=lambda *_a, **_k: plan)
    )


@pytest.mark.parametrize(
    "score,accepted,degraded", [(0.01, False, False), (None, False, True), (0.95, True, False)]
)
@pytest.mark.parametrize("asynchronous", [False, True])
def test_every_facet_needs_its_own_sufficient_score(score, accepted, degraded, asynchronous):
    workflow = workflow_for((0.95, score))
    result = (
        asyncio.run(workflow.aretrieve("比较", include_corrections=False))
        if asynchronous
        else workflow.retrieve("比较", include_corrections=False)
    )
    assert result.should_generate is accepted
    assert result.degraded is degraded
    assert result.diagnostics["facet_coverage"]["required"]
    assert (not result.diagnostics["facet_coverage"]["missing"]) is accepted
    assert all(
        "缓存中的无关方面" not in d.metadata.get("matched_facets", []) for d in result.documents
    )


def test_same_child_can_support_two_facets_without_losing_either():
    result = workflow_for(same_child=True).retrieve("比较", include_corrections=False)
    assert result.should_generate and len(result.documents) == 1
    assert len(result.documents[0].metadata["facet_support"]) == 2


def test_scope_is_part_of_facet_identity_and_final_coverage():
    from core.retrieval.coverage import recheck_coverage

    workflow = workflow_for()
    left = workflow.retrieve("比较", filter_expr='source == "A"', include_corrections=False)
    right = workflow.retrieve("比较", filter_expr='source == "B"', include_corrections=False)
    repeated = workflow.retrieve("比较", filter_expr='source == "A"', include_corrections=False)
    left_ids = left.diagnostics["plan"]["facet_ids"]
    right_ids = right.diagnostics["plan"]["facet_ids"]
    assert set(left_ids).isdisjoint(right_ids)
    assert repeated.diagnostics["plan"]["facet_ids"] == left_ids
    merged = {
        **left.diagnostics,
        "plan": {**left.diagnostics["plan"], "facet_ids": left_ids + right_ids, "facet_count": 4},
    }
    assert not recheck_coverage(left.documents, merged)["should_generate"]
    assert recheck_coverage(left.documents + right.documents, merged)["should_generate"]
    assert recheck_coverage(repeated.documents, left.diagnostics)["should_generate"]


def test_final_generation_budget_rechecks_kept_evidence():
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill, GenerateSkillConfig
    from core.retrieval.evidence import documents_to_evidence

    result = workflow_for(long_second=True).retrieve("比较", include_corrections=False)
    assert result.should_generate
    context = SkillContext(
        messages=[HumanMessage(content="比较")],
        shared_state={
            "retrieval_evidence": documents_to_evidence(result.documents),
            "retrieval_diagnostics": result.diagnostics,
        },
    )
    prepared = GenerateSkill(
        GenerateSkillConfig(max_context_tokens=256)
    )._prepare_retrieval_evidence(context, "比较")
    assert len(prepared["evidence"]) == 1
    assert context.shared_state["generation_coverage"]["should_generate"] is False
    assert result.diagnostics["should_generate"] is True


def test_parent_and_child_fallback_only_cover_present_witnesses(monkeypatch):
    from core.retrieval.coverage import recheck_coverage
    from core.retrieval.evidence import (
        documents_to_evidence,
        evidence_to_document,
        prepare_evidence,
    )
    from documents.parent_store import expand_to_parents

    result = workflow_for().retrieve("比较", include_corrections=False)
    for doc in result.documents:
        doc.metadata["parent_id"] = "parent"
    text = "\n".join(d.page_content for d in result.documents)
    monkeypatch.setattr(
        "documents.parent_store.get_parent_store",
        lambda: SimpleNamespace(
            get_many=lambda _ids: {"parent": {"content": text + "长内容" * 800}}
        ),
    )
    parents = expand_to_parents(result.documents)
    assert len(parents) == 1
    assert recheck_coverage(parents, result.diagnostics)["should_generate"]
    prepared = prepare_evidence(documents_to_evidence(parents), token_budget=256)
    kept = [evidence_to_document(e) for e in prepared["evidence"]]
    assert len(kept) == 1
    assert not recheck_coverage(kept, result.diagnostics)["should_generate"]


def test_recheck_cannot_promote_prior_terminal_or_trust_labels():
    from core.retrieval.coverage import recheck_coverage

    result = workflow_for().retrieve("比较", include_corrections=False)
    terminal = {**result.diagnostics, "state": "conflict", "should_generate": False}
    assert recheck_coverage(result.documents, terminal)["state"] == "conflict"
    assert recheck_coverage(result.documents, terminal)["should_generate"] is False
    for doc in result.documents:
        doc.metadata.pop("facet_support")
    checked = recheck_coverage(result.documents, result.diagnostics)
    assert not checked["should_generate"] and checked["degraded"]


def test_retrieval_filter_and_multiple_tool_scopes_recheck_the_union():
    from agent.skills.base import SkillContext, SkillResult, SkillStatus
    from agent.skills.retrieve.skill import RetrieveSkill
    from core.retrieval.coverage import recheck_coverage
    from core.retrieval.evidence import evidence_to_document

    workflow = workflow_for()
    left = workflow.retrieve("比较", filter_expr='source == "A"', include_corrections=False)
    right = workflow.retrieve("比较", filter_expr='source == "B"', include_corrections=False)
    skill = RetrieveSkill()
    missing = skill._retrieval_shared_updates(left.documents[:1], left.diagnostics)
    assert missing["retrieval_diagnostics"]["should_generate"] is False
    results = [
        SkillResult(
            status=SkillStatus.SUCCESS,
            state_updates={
                "shared_state": skill._retrieval_shared_updates(
                    result.documents, result.diagnostics
                )
            },
        )
        for result in (left, right)
    ]
    merged = skill._merge_call_results(
        SkillContext(messages=[]),
        [{"id": "left", "name": "rag_retrieve"}, {"id": "right", "name": "rag_retrieve"}],
        results,
    )
    shared = merged.state_updates["shared_state"]
    diagnostics = shared["retrieval_diagnostics"]
    docs = [evidence_to_document(item) for item in shared["retrieval_evidence"]]
    assert len(diagnostics["facet_coverage"]["required"]) == 4
    assert recheck_coverage(docs, diagnostics)["should_generate"]
    assert not recheck_coverage(docs[:2], diagnostics)["should_generate"]


def test_selector_prefers_supported_facet_over_earlier_weak_hits():
    from core.retrieval.coverage import facet_id, mark_facet
    from core.retrieval.selector import select_evidence

    ids = [facet_id(name) for name in ("A", "B")]
    documents = [
        mark_facet(
            Document(page_content=text, metadata={"rerank_probability": score}), identity, label
        )
        for text, score, identity, label in [
            ("weak evidence", 0.01, ids[0], "A"),
            ("strong B evidence", 0.95, ids[1], "B"),
            ("strong A evidence", 0.95, ids[0], "A"),
        ]
    ]
    selected = select_evidence(documents, final_k=2, facets=ids)
    assert {doc.page_content for doc in selected} == {"strong A evidence", "strong B evidence"}


def test_truncated_or_changed_witness_never_keeps_support():
    from core.retrieval.coverage import recheck_coverage

    result = workflow_for().retrieve("比较", include_corrections=False)
    result.documents[1].page_content = "替换后的无关正文"
    checked = recheck_coverage(result.documents, result.diagnostics)
    assert not checked["should_generate"] and checked["degraded"]
    missing_ids = {**result.diagnostics, "plan": {"facet_count": 2}}
    assert recheck_coverage(result.documents, missing_ids)["should_generate"] is False


@pytest.mark.parametrize("evidence", [[], [{"broken": "shape"}], "not a list"])
def test_invalid_or_empty_wire_cannot_fall_back_past_facet_check(evidence):
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill

    result = workflow_for().retrieve("比较", include_corrections=False)
    context = SkillContext(
        messages=[HumanMessage(content="比较")],
        shared_state={
            "retrieval_evidence": evidence,
            "retrieval_diagnostics": result.diagnostics,
        },
    )
    skill = GenerateSkill()
    skill._prepare_retrieval_evidence(context, "比较")
    assert context.shared_state["generation_coverage"]["should_generate"] is False
    assert skill._workflow_terminal_result(context) is not None


def test_public_facet_diagnostics_use_ids_and_terminal_does_not_print_them():
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill

    result = workflow_for((0.95, 0.01)).retrieve("比较", include_corrections=False)
    assert "方面乙" not in str(result.diagnostics)
    assert result.diagnostics["uncovered_facets"] == [result.diagnostics["plan"]["facet_ids"][1]]
    context = SkillContext(
        messages=[HumanMessage(content="比较")],
        shared_state={"retrieval_diagnostics": result.diagnostics},
    )
    terminal = GenerateSkill._workflow_terminal_result(context)
    assert all(
        identity not in terminal.messages[0].content
        for identity in result.diagnostics["plan"]["facet_ids"]
    )


def test_already_supported_facet_does_not_waste_final_slots():
    from core.retrieval.coverage import facet_id, mark_facet, merge_support
    from core.retrieval.selector import select_evidence

    def doc(text, facet):
        return mark_facet(
            Document(page_content=text, metadata={"rerank_probability": 0.95}),
            facet_id(facet),
            facet,
        )

    shared = doc("共同片段", "A")
    shared.metadata["facet_support"] = merge_support(
        shared.metadata["facet_support"], doc("共同片段", "B").metadata["facet_support"]
    )
    selected = select_evidence(
        [shared, doc("重复B片段", "B"), doc("仅C片段", "C"), doc("仅D片段", "D")],
        final_k=3,
        facets=[facet_id(name) for name in "ABCD"],
    )
    assert [item.page_content for item in selected] == ["共同片段", "仅C片段", "仅D片段"]


@pytest.mark.parametrize("count", [2, True, "1"])
def test_invalid_facet_count_cannot_reduce_requirements_or_replace_conflict(count):
    from core.retrieval.coverage import recheck_coverage

    result = workflow_for().retrieve("比较", include_corrections=False)
    diagnostic = {
        **result.diagnostics,
        "plan": {"facet_count": count, "facet_ids": result.diagnostics["plan"]["facet_ids"][:1]},
    }
    assert recheck_coverage(result.documents, diagnostic)["should_generate"] is False
    diagnostic.update(state="conflict", should_generate=False)
    assert recheck_coverage(result.documents, diagnostic)["state"] == "conflict"


def test_mcp_wire_keeps_scoped_support_for_final_recheck():
    from agent.mcp.retrieval_server import MCPRetrievalServer
    from agent.skills.retrieve.skill import RetrieveSkill
    from core.retrieval.coverage import recheck_coverage

    result = workflow_for().retrieve("比较", filter_expr='source == "A"', include_corrections=False)
    wire = {
        "documents": MCPRetrievalServer._format_documents(result.documents),
        "diagnostics": result.diagnostics,
    }
    restored, diagnostics = RetrieveSkill._raw_workflow_documents(wire)
    assert recheck_coverage(restored, diagnostics)["should_generate"]
    assert not recheck_coverage(restored[:1], diagnostics)["should_generate"]
