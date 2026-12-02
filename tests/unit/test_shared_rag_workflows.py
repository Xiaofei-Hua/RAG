"""Public contracts for source-qualified routing and evidence-limited refusals."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import HumanMessage


@pytest.mark.parametrize("method", ["classify", "aclassify"])
def test_a_named_document_question_uses_no_intent_model(monkeypatch, method):
    import asyncio

    from core.intent import classifier

    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    model = Mock()
    query = "According to Birch Roster.txt, where are the rehearsal keys kept?"
    instance = classifier.IntentClassifier(model)
    decision = (
        instance.classify(query) if method == "classify" else asyncio.run(instance.aclassify(query))
    )
    assert decision.needs_retrieval and decision.retrieval_only is True
    model.with_structured_output.assert_not_called()


@pytest.mark.parametrize("entry", ["fast", "thinking"])
@pytest.mark.parametrize("available", [True, False])
def test_missing_scoped_fact_uses_current_passage_and_question_language(
    monkeypatch, entry, available
):
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill
    from core import fast_mode
    from core.retrieval.evidence import documents_to_evidence
    from core.retrieval.workflow import EvidenceState

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    registry = Mock()
    registry.visible_metadata.side_effect = lambda rows: [available] * len(rows)
    monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)

    def document(name):
        return Document(
            page_content="The service sheet specifies the exterior finish.",
            metadata={
                "source": name,
                "document_id": "catalog",
                "ingestion_generation": "new",
                "file_hash": "1" * 64,
                "chunk_id": "line",
            },
        )

    docs = [document("Robin register.txt"), document("Birch catalog.txt")]
    question = (
        "What is the storage temperature of the Birch catalog according to the supplied notes?"
    )
    diagnostics = {"state": "weak", "should_generate": False, "degraded": False}
    if entry == "fast":
        result = fast_mode._prepare_generation(
            question,
            docs,
            SimpleNamespace(
                state=EvidenceState.WEAK, should_generate=False, diagnostics=diagnostics
            ),
            12,
        )
        answer, sources = result.answer, result.sources
    else:
        context = SkillContext(
            messages=[HumanMessage(content=question)],
            shared_state={
                "retrieval_diagnostics": diagnostics,
                "retrieval_evidence": documents_to_evidence(docs),
            },
        )
        result = GenerateSkill().execute(context)
        answer = result.messages[0].content
        sources = result.state_updates["shared_state"]["generation_evidence"]
    assert "storage temperature" in answer.lower() if available else "证据1" not in answer
    assert "现有资料" not in answer
    assert [item["source"] for item in sources] == (["Birch catalog.txt"] if available else [])
    assert ("[证据1]" in answer) is available


def test_document_lookup_does_not_capture_uploads_or_filenames_mentioned_in_other_work():
    from core.intent.document_request import explicit_document_query

    for query in (
        "Upload Meadow Card.pdf",
        "请删除《礼堂簿.txt》",
        "write a rhyme about a file named chair.txt",
        "Please answer in Chinese.",
        "what does the word ‘journal’ mean?",
    ):
        assert not explicit_document_query(query)
    assert explicit_document_query("请根据《排班簿》，早班在哪儿集合？")


def test_custom_profile_keeps_its_own_refusal_and_classifier(monkeypatch):
    from core.generation import terminal_notice
    from core.intent.classifier import IntentClassifier
    from core.prompts.domain_profile import DomainProfile

    profile = DomainProfile.general()
    profile.name = "custom"
    monkeypatch.setattr("core.prompts.domain_profile.get_active_profile", lambda: profile)
    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    monkeypatch.setenv("PERSONAL_RAG_CONTROL_ENABLED", "true")
    question = "According to Birch Roster.txt, where are the rehearsal keys kept?"
    assert IntentClassifier(Mock())._document_intent(question) is None
    assert (
        terminal_notice(question, "weak", {}, [], empty="empty", weak="custom refusal")[0]
        == "custom refusal"
    )


@pytest.mark.parametrize("mode", ["fast", "thinking"])
def test_source_lookup_failure_is_unknown_and_never_cites_private_text(monkeypatch, mode):
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill
    from core import fast_mode
    from core.retrieval.evidence import documents_to_evidence

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    registry = Mock()
    registry.visible_metadata.side_effect = RuntimeError("unavailable")
    monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)
    docs = [
        Document(
            page_content="private",
            metadata={
                "source": "Birch Roster.txt",
                "chunk_id": "line",
                "document_id": "pub",
                "file_hash": "a" * 64,
                "ingestion_generation": "new",
            },
        )
    ]
    question = "According to Birch Roster.txt, when is the meeting?"
    diagnostic = {"state": "weak", "should_generate": False}
    if mode == "fast":
        result = fast_mode._terminal_result("weak", docs, diagnostic, 2, question)
        assert (
            result.retrieval_diagnostics["degraded"]
            and result.retrieval_diagnostics["max_relevance"] is None
        )
        answer, sources = result.answer, result.sources
    else:
        result = GenerateSkill().execute(
            SkillContext(
                messages=[HumanMessage(content=question)],
                shared_state={
                    "retrieval_diagnostics": diagnostic,
                    "retrieval_evidence": documents_to_evidence(docs),
                },
            )
        )
        assert result.metadata["degraded"] and result.metadata["confidence"] is None
        answer, sources = (
            result.messages[0].content,
            result.state_updates["shared_state"]["generation_evidence"],
        )
    assert not sources and "private" not in answer and "[证据" not in answer


def test_retrieval_can_see_the_operand_specified_only_after_the_document_name():
    from agent.skills.agent.skill import AgentSkill
    from agent.skills.base import SkillContext

    tools = [SimpleNamespace(name=name) for name in ("rag_retrieve", "calculator")]
    agent = AgentSkill(tools=tools)
    question = (
        "Read the assembly manual, then use the calculator for the wire length of nine coils."
    )
    result = agent.execute(SkillContext(messages=[HumanMessage(content=question)]))
    call = result.messages[0].tool_calls[0]
    assert call["name"] == "rag_retrieve" and "wire length" in call["args"]["query"]
    assert (
        result.state_updates["shared_state"]["document_action"]["query"]
        == "Read the assembly manual"
    )


def test_terminal_after_a_rewrite_answers_the_original_question(monkeypatch):
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill
    from core.retrieval.evidence import documents_to_evidence

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    registry = Mock()
    registry.visible_metadata.side_effect = lambda rows: [True] * len(rows)
    monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)
    original = (
        "What is the storage temperature of the Alder box Q5 according to the shipping notes?"
    )
    doc = Document(
        page_content="The notes specify the width of the lid.",
        metadata={
            "source": "Alder box Q5.txt",
            "document_id": "box",
            "chunk_id": "lid",
            "ingestion_generation": "new",
            "file_hash": "b" * 64,
        },
    )
    ctx = SkillContext(
        messages=[HumanMessage(content=original), HumanMessage(content="查找该箱子的温度规格")],
        rewrite_count=1,
        shared_state={
            "correction_original_question": original,
            "retrieval_diagnostics": {"state": "weak", "should_generate": False},
            "retrieval_evidence": documents_to_evidence([doc]),
        },
    )
    result = GenerateSkill().execute(ctx)
    assert (
        "storage temperature" in result.messages[0].content
        and "[证据1]" in result.messages[0].content
    )
    assert (
        result.state_updates["shared_state"]["generation_evidence"][0]["source"]
        == "Alder box Q5.txt"
    )


@pytest.mark.parametrize("retired,filtered", [(False, False), (True, False), (False, True)])
def test_document_checked_before_rewrite_only_supports_a_current_scoped_refusal(
    monkeypatch, retired, filtered
):
    from langchain_core.messages import AIMessage, ToolMessage

    from agent.harness.orchestrator import _build_request_shared_state
    from agent.skills.base import SkillContext
    from agent.skills.generate.skill import GenerateSkill
    from agent.skills.grade.skill import GradeSkill
    from core.retrieval.evidence import documents_to_evidence

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    registry = Mock()
    registry.visible_metadata.side_effect = lambda rows: [not retired] * len(rows)
    monkeypatch.setattr("documents.document_registry.get_document_registry", lambda: registry)
    question = "What is the voltage of the Larch spool Q8 according to the repair notes?"
    doc = Document(
        page_content="The repair notes specify the winding direction.",
        metadata={
            "source": "Larch spool Q8.txt",
            "document_id": "spool",
            "chunk_id": "one",
            "ingestion_generation": "g1",
            "file_hash": "a" * 64,
        },
    )
    call = {"name": "rag_retrieve", "id": "r", "args": {"query": question}}
    ctx = SkillContext(
        messages=[
            HumanMessage(content=question),
            AIMessage(content="", tool_calls=[call]),
            ToolMessage(content="source checked", tool_call_id="r"),
        ],
        shared_state={
            **_build_request_shared_state(question=question),
            "retrieval_diagnostics": {
                "state": "accept",
                "should_generate": True,
                "degraded": False,
                "filter_fingerprint": "none",
            },
            "retrieval_evidence": documents_to_evidence([doc]),
        },
    )
    grader = GradeSkill()
    monkeypatch.setattr(grader, "_grade", lambda *args: False)
    first = grader.execute(ctx)
    assert first.next_action == "rewrite"
    from agent.skills.rewrite.skill import RewriteSkill

    rewrite = RewriteSkill()
    rewrite._chain = SimpleNamespace(invoke=lambda _vals: "another lookup")
    updated = rewrite.execute(ctx)
    ctx.shared_state.update(updated.state_updates.get("shared_state", {}))
    ctx.shared_state.update(
        retrieval_evidence=[],
        retrieval_diagnostics={
            "state": "weak",
            "should_generate": False,
            "degraded": False,
            "filter_fingerprint": "changed" if filtered else "none",
        },
    )
    ctx.messages.append(HumanMessage(content="尝试查找更多资料"))
    ctx.rewrite_count = 1
    final = GenerateSkill().execute(ctx)
    sources = final.state_updates["shared_state"]["generation_evidence"]
    assert [s["source"] for s in sources] == (
        [] if (retired or filtered) else ["Larch spool Q8.txt"]
    )
    assert ("[证据1]" in final.messages[0].content) is bool(sources)
    assert not _build_request_shared_state(ctx.shared_state, question="Next request").get(
        "retrieval_checked_source"
    )


@pytest.mark.parametrize(
    "query,source",
    [
        ("According to North Bay Dispatch.txt, when is the review?", "North Bay.txt"),
        ("According to West Meadow Notes.txt, when does the desk close?", "Meadow Notes.txt"),
        ("According to Bay NOTES.txt, what is the length?", "Bay Notes.txt"),
        ("Using Sky Hill.docx, what was the fee?", "Sky Hill.pdf"),
        ("查《海岑物料盘二号.txt》的状态？", "海岑物料盘.txt"),
    ],
)
def test_named_receipt_never_substitutes_a_similar_filename(query, source):
    from core.intent.document_request import mentions_source

    assert not mentions_source(query, source)
