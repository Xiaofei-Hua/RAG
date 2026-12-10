"""Follow an earlier named source through the compiled rewrite loop and request reset."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from langchain_core.documents import Document
from langchain_core.messages import ToolMessage


def test_rewritten_refusal_cites_the_checked_source_only_for_its_own_request(
    monkeypatch, tmp_path, tmp_data_dir
):
    from agent.harness.orchestrator import AgentHarness, HarnessConfig
    from agent.mcp.tool_calls import current_tool_calls
    from agent.skills.base import SkillResult
    from core.retrieval.evidence import documents_to_evidence
    from documents.document_registry import chunk_identity, get_document_registry

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    name, content = "Alder crate Q9.txt", "The crate has a plywood lid."
    question = "What is the shelf life of the Alder crate Q9 according to the packing notes?"
    registry = get_document_registry()
    identity = chunk_identity("crate", 0, content)
    registry.put("crate", name, "processing", 0, 1.0, len(content), "a" * 64)
    registry.begin_ingestion("crate", "g1")
    registry.set_manifest("crate", "g1", [identity])
    registry.publish_ingestion("crate", "g1")
    evidence = documents_to_evidence(
        [
            Document(
                page_content=content,
                metadata={
                    "source": name,
                    "document_id": "crate",
                    "ingestion_generation": "g1",
                    "file_hash": "a" * 64,
                    "chunk_id": identity,
                },
            )
        ]
    )

    harness = AgentHarness(
        config=HarnessConfig(checkpoint_path=str(tmp_path / "checkpoints.db"), use_memory=True),
        llm=MagicMock(),
    )
    harness.register_defaults()
    agent = harness.registry.get("agent")
    monkeypatch.setattr(
        agent, "execute", lambda ctx: agent._retrieval_result("rag_retrieve", ctx.question)
    )
    grades = []

    def grade(*args):
        grades.append(False)
        return False

    monkeypatch.setattr(harness.registry.get("grade"), "_grade", grade)
    harness.registry.get("rewrite")._chain = SimpleNamespace(
        invoke=lambda *_a, **_kw: "查找包装期限"
    )
    observed = []

    def retrieve(ctx):
        hits = evidence if not observed else []
        observed.append(ctx.question)
        diagnostic = {
            "state": "accept" if hits else "weak",
            "should_generate": bool(hits),
            "degraded": False,
            "filter_fingerprint": "none",
        }
        return SkillResult(
            messages=[
                ToolMessage(
                    content="lookup", tool_call_id=current_tool_calls(ctx.messages)[0]["id"]
                )
            ],
            state_updates={
                "shared_state": {"retrieval_evidence": hits, "retrieval_diagnostics": diagnostic}
            },
        )

    monkeypatch.setattr(harness.registry.get("retrieve"), "execute", retrieve)
    try:
        first = harness.invoke(question, thread_id="reused")
        assert observed == [question, "查找包装期限"] and grades == [False]
        assert [item["source"] for item in first["shared_state"]["generation_evidence"]] == [name]
        assert (
            "shelf life" in first["messages"][-1].content
            and "[证据1]" in first["messages"][-1].content
        )
        second = harness.invoke(question, thread_id="reused")
        assert observed == [question, "查找包装期限", question]
        assert not second["shared_state"].get("retrieval_checked_source")
        assert second["shared_state"]["generation_evidence"] == []
        assert "[证据" not in second["messages"][-1].content
    finally:
        harness.close()
