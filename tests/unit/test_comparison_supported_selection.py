"""Keep comparison ownership without weakening existing evidence decisions."""

import asyncio
import json
from dataclasses import replace
from pathlib import Path

import pytest
from langchain_core.documents import Document

from core.retrieval.comparison_selection import select_supported_comparison
from core.retrieval.planner import RetrievalPlanner
from core.retrieval.workflow import RetrievalWorkflow

QUESTION = (
    "Compare the recorded airflow rates and power consumption of the Alder blower and "
    "the Birch blower, expressing airflow in cubic metres per hour, and say which has "
    "the larger value for each property."
)


def documents():
    return [
        Document(
            page_content=text,
            metadata={"source": f"record-{i}.txt", "rerank_probability": 0.9},
        )
        for i, text in enumerate(
            [
                "Alder blower specification. The recorded airflow rate is 0.4 m³/s at 85 Pa. Power consumption is 190 W.",
                "Birch blower specification. The recorded airflow rate is 0.5 m³/s at 85 Pa. Power consumption is 210 W.",
                "苇溪风机风量记录。测试静压为55 Pa时，记录风量为0.24立方米每秒。",
            ]
        )
    ]


def run_workflow(docs, query, asynchronous):
    class Retriever:
        def __init__(self):
            self.calls = 0

        def retrieve(self, query, **kwargs):
            self.calls += 1
            return docs

        async def aretrieve(self, query, **kwargs):
            return self.retrieve(query, **kwargs)

    retriever = Retriever()
    workflow = RetrievalWorkflow(retriever=retriever)
    args = {"final_k": len(docs), "include_corrections": False}
    result = (
        asyncio.run(workflow.aretrieve(query, **args))
        if asynchronous
        else workflow.retrieve(query, **args)
    )
    return result, retriever.calls


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_complete_comparison_stops_unrelated_backfill(monkeypatch, asynchronous, enabled):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", str(enabled).lower())
    docs = documents()
    result, calls = run_workflow(docs, QUESTION, asynchronous)
    assert [d.page_content for d in result.documents] == [
        d.page_content for d in (docs[:2] if enabled else docs)
    ]
    assert result.should_generate and result.state.value == "accept"
    assert calls == 2


def test_original_metadata_conflict_is_preserved(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", "true")
    docs = documents()
    for index, revision in [(0, "A"), (2, "B")]:
        docs[index].metadata.update(
            document_family="operating-spec",
            applicability="same",
            status="active",
            authority=5,
            revision=revision,
        )
    result, _ = run_workflow(docs, QUESTION, False)
    assert result.state.value == "conflict"
    assert not result.should_generate
    assert {d.page_content for d in result.documents} == {d.page_content for d in docs}


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", "true")
    return RetrievalPlanner().plan(QUESTION, final_k=4)


def test_partial_conflicting_record_is_kept_even_with_low_known_score(enabled):
    docs = documents()
    partial = Document(
        page_content="Alder blower power consumption is 220 W.",
        metadata={"source": "partial.txt", "rerank_probability": 0.1},
    )
    docs.append(partial)
    selected = select_supported_comparison(QUESTION, docs, enabled)
    assert selected == [docs[0], docs[1], partial]
    assert all(any(item is original for original in docs) for item in selected)


@pytest.mark.parametrize("score", [None, float("nan")])
def test_unknown_relevance_preserves_original_evidence(enabled, score):
    docs = documents()
    docs[-1].metadata["rerank_probability"] = score
    assert select_supported_comparison(QUESTION, docs, enabled) is docs
    assert docs[-1].metadata["rerank_probability"] is score


@pytest.mark.parametrize(
    "query",
    [
        QUESTION + " Also explain the maintenance policy.",
        QUESTION.replace("expressing airflow", "expressing cost"),
        QUESTION.replace("for each property", "according to the common policy"),
    ],
)
def test_unrepresented_question_obligations_keep_original_context(enabled, query):
    docs = documents()
    plan = RetrievalPlanner().plan(query, final_k=3)
    assert select_supported_comparison(query, docs, plan) is docs


@pytest.mark.parametrize("reference", ["See the common policy.", "按表测试，详见附录。", "[12]"])
def test_explicit_source_dependencies_keep_supplement(enabled, reference):
    docs = documents()
    docs[0].page_content += " " + reference
    assert select_supported_comparison(QUESTION, docs, enabled) is docs


def test_missing_property_support_is_not_enough_to_trim(enabled):
    docs = documents()
    docs[1].page_content = "Birch blower recorded airflow rate is 0.5 m³/s."
    assert select_supported_comparison(QUESTION, docs, enabled) is docs


def test_explicit_absence_is_kept_without_fabricating_zero(enabled):
    docs = documents()
    docs[
        1
    ].page_content = "Birch blower operating record. No airflow rate is specified in this record."
    query = "Compare the recorded airflow rates of the Alder blower and the Birch blower."
    plan = RetrievalPlanner().plan(query, final_k=3)
    assert select_supported_comparison(query, docs, plan) == docs[:2]
    assert "No airflow" in docs[1].page_content


def test_name_boundary_does_not_merge_distinct_devices(enabled):
    docs = documents()
    docs[2].page_content = "Alder blowerplus recorded airflow rate is 0.24 m³/s."
    assert select_supported_comparison(QUESTION, docs, enabled) == docs[:2]


def test_disabled_untyped_and_failure_paths_are_original(monkeypatch, enabled):
    docs = documents()
    assert select_supported_comparison(QUESTION, docs, replace(enabled, facet_anchors=())) is docs
    monkeypatch.delenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED")
    assert select_supported_comparison(QUESTION, docs, enabled) is docs
    monkeypatch.setenv("RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED", "true")

    def unavailable(*args, **kwargs):
        raise RuntimeError("witness unavailable")

    monkeypatch.setattr("core.retrieval.comparison_selection.comparison_witness", unavailable)
    assert select_supported_comparison(QUESTION, docs, enabled) is docs
    assert [doc.metadata["rerank_probability"] for doc in docs] == [0.9] * 3


@pytest.mark.parametrize("asynchronous", [False, True])
def test_corrective_round_uses_current_plan_and_same_selection(enabled, asynchronous):
    docs = documents()

    class Retriever:
        calls = 0

        def retrieve(self, query, **kwargs):
            self.calls += 1
            return [docs[0], docs[2]] if self.calls <= 2 else docs

        async def aretrieve(self, query, **kwargs):
            return self.retrieve(query, **kwargs)

    retriever = Retriever()
    workflow = RetrievalWorkflow(retriever=retriever)
    args = {"final_k": 3, "include_corrections": False}
    result = (
        asyncio.run(workflow.aretrieve(QUESTION, **args))
        if asynchronous
        else workflow.retrieve(QUESTION, **args)
    )
    assert retriever.calls == 3
    assert result.should_generate
    assert [d.page_content for d in result.documents] == [d.page_content for d in docs[:2]]


def test_exposed_selection_golden_preserves_scope_and_all_conflicts(enabled):
    cases = json.loads(
        (Path(__file__).parents[1] / "fixtures/comparison_supported_selection.json").read_text()
    )
    for case in cases:
        docs = [
            Document(page_content=item["content"], metadata=item["metadata"])
            for item in case["documents"]
        ]
        plan = RetrievalPlanner().plan(case["question"], final_k=len(docs))
        selected = select_supported_comparison(case["question"], docs, plan)
        assert [d.metadata["source"] for d in selected] == case["expected_sources"], case["id"]
