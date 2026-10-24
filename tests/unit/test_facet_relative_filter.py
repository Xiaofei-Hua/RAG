import asyncio

import pytest
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage

from agent.skills.base import SkillContext
from agent.skills.retrieve.skill import RetrieveSkill
from core.retrieval.workflow import RetrievalWorkflow


@pytest.mark.parametrize("asynchronous", [False, True])
def test_two_strong_facets_survive_post_workflow_filter(monkeypatch, tmp_data_dir, asynchronous):
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")

    class Retriever:
        def retrieve(self, query, **kwargs):
            first = query.startswith("Ada")
            return [
                Document(
                    page_content=(
                        "Ada Vale was born in 1954." if first else "Ben Rowe was born in 1882."
                    ),
                    metadata={
                        "source": "ada.txt" if first else "ben.txt",
                        "rerank_applied": True,
                        "rerank_score": 4.0 if first else 3.0,
                        "rerank_probability": 0.982 if first else 0.953,
                    },
                )
            ]

        async def aretrieve(self, *args, **kwargs):
            return self.retrieve(*args, **kwargs)

    skill = RetrieveSkill()
    skill._workflow = RetrievalWorkflow(retriever=Retriever())
    ctx = SkillContext(
        messages=[HumanMessage(content="Who was born earlier, Ada Vale or Ben Rowe?")]
    )
    result = asyncio.run(skill.aexecute(ctx)) if asynchronous else skill.execute(ctx)
    shared = result.state_updates["shared_state"]
    assert {r["source"] for r in shared["retrieval_evidence"]} == {"ada.txt", "ben.txt"}
    assert shared["retrieval_diagnostics"]["should_generate"] is True
    assert shared["retrieval_diagnostics"]["facet_coverage"]["missing"] == []


@pytest.mark.parametrize(
    "invalid", ["absolute_floor", "unknown", "weak", "scope", "trimmed", "no_plan"]
)
def test_relative_exception_never_replaces_absolute_or_witness_checks(invalid):
    from core.retrieval.coverage import facet_id, mark_facet

    a = Document(
        page_content="Ada born 1954",
        metadata={"rerank_applied": True, "rerank_score": 4, "rerank_probability": 0.982},
    )
    b = Document(
        page_content="Ben born 1882",
        metadata={"rerank_applied": True, "rerank_score": 3, "rerank_probability": 0.953},
    )
    ids = [facet_id("Ada", "scope-a"), facet_id("Ben", "scope-a")]
    docs = [mark_facet(a, ids[0], "Ada"), mark_facet(b, ids[1], "Ben")]
    diagnostics = {"plan": {"facet_ids": ids, "facet_count": 2}}
    if invalid == "absolute_floor":
        docs[1].metadata["rerank_score"] = -8
    elif invalid == "unknown":
        docs[1].metadata["facet_support"][0]["score"] = None
    elif invalid == "weak":
        docs[1].metadata["facet_support"][0]["score"] = 0.1
    elif invalid == "scope":
        diagnostics["plan"]["facet_ids"] = [facet_id("Ada", "other"), facet_id("Ben", "other")]
    elif invalid == "trimmed":
        docs[1].page_content = "Ben"
    else:
        diagnostics = None
    assert RetrieveSkill()._filter_by_rerank_score(docs, diagnostics) == [docs[0]]


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_overlapping_facets_keep_their_best_scoring_provenance(
    monkeypatch, tmp_data_dir, asynchronous, reverse
):
    monkeypatch.setenv("RETRIEVAL_COMPARISON_FACETS_ENABLED", "true")
    monkeypatch.setenv("RETRIEVAL_WORKFLOW_ENABLED", "true")

    class Retriever:
        def retrieve(self, query, **kwargs):
            first = query.startswith("Ada")
            return [
                Document(
                    page_content=f"{name} was born in {year}.",
                    metadata={
                        "source": source,
                        "rerank_applied": True,
                        "rerank_score": score if matched else -4.0,
                    },
                )
                for name, year, source, score, matched in [
                    ("Ada Vale", 1954, "ada.txt", 4.0, first),
                    ("Ben Rowe", 1882, "ben.txt", 3.0, not first),
                ]
            ]

        async def aretrieve(self, *args, **kwargs):
            return self.retrieve(*args, **kwargs)

    skill = RetrieveSkill()
    skill._workflow = RetrievalWorkflow(retriever=Retriever())
    names = "Ben Rowe or Ada Vale" if reverse else "Ada Vale or Ben Rowe"
    ctx = SkillContext(messages=[HumanMessage(content=f"Who was born earlier, {names}?")])
    result = asyncio.run(skill.aexecute(ctx)) if asynchronous else skill.execute(ctx)
    shared = result.state_updates["shared_state"]
    assert {r["source"] for r in shared["retrieval_evidence"]} == {"ada.txt", "ben.txt"}
    assert shared["retrieval_diagnostics"]["should_generate"] is True
    assert shared["retrieval_diagnostics"]["facet_coverage"]["missing"] == []


@pytest.mark.parametrize(
    "scores", [(None, 3.0), (3.0, None), (3.0, 3.0), (-4.0, None), (None, None)]
)
def test_merge_keeps_known_score_and_separate_support_without_mutation(scores):
    from core.retrieval.coverage import facet_id, mark_facet
    from core.retrieval.selector import select_evidence

    ids = [facet_id("Ada", "scope"), facet_id("Ben", "scope")]
    docs = [
        mark_facet(
            Document(
                page_content="A shared record",
                metadata={"source": "a.txt", "rerank_applied": True, "rerank_score": score},
            ),
            identity,
            name,
        )
        for score, identity, name in zip(scores, ids, ["Ada", "Ben"])
    ]
    before = [doc.model_dump() for doc in docs]
    selected = select_evidence(docs, final_k=1, facets=ids)
    assert selected[0].metadata["rerank_score"] == max(
        (s for s in scores if s is not None), default=None
    )
    support = selected[0].metadata["facet_support"]
    assert len(support) == 2
    assert [record["score"] for record in support] == [
        doc.metadata["facet_support"][0]["score"] for doc in docs
    ]
    assert [doc.model_dump() for doc in docs] == before


def test_best_hit_replaces_stale_scoring_fields_as_one_record():
    from core.retrieval.coverage import evidence_relevance, mark_facet
    from core.retrieval.selector import select_evidence

    old = mark_facet(
        Document(page_content="Same fact", metadata={"source": "a.txt", "grade_score": 0.1}),
        "facet-a",
        "Ada",
    )
    new = mark_facet(
        Document(
            page_content="Same fact",
            metadata={"source": "a.txt", "rerank_applied": True, "rerank_score": 3},
        ),
        "facet-b",
        "Ben",
    )
    selected = select_evidence([old, new], final_k=1, facets=["facet-a", "facet-b"])
    assert evidence_relevance(selected[0]) == evidence_relevance(new)
    assert "grade_score" not in selected[0].metadata
    assert [r["score"] for r in selected[0].metadata["facet_support"]] == [
        0.1,
        evidence_relevance(new),
    ]
