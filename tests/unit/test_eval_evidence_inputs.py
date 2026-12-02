"""Structured evaluation evidence supersedes legacy tool payloads."""

from types import SimpleNamespace

from langchain_core.messages import AIMessage, ToolMessage

from agent.eval.capture import _sources_to_docs
from agent.eval.runner import EvalRunner


def test_legacy_capture_source_without_a_score_is_unknown():
    assert _sources_to_docs([SimpleNamespace(content="原件")])[0]["score"] is None


def test_explicit_retrieval_evidence_does_not_parse_unrelated_legacy_tool_payload():
    result = {
        "messages": [
            ToolMessage(content=[{"type": "object", "text": {"value": 5}}], tool_call_id="tool"),
            AIMessage(content="已核对。"),
        ],
        "shared_state": {
            "retrieval_evidence": [{"content": "原件", "source": "record", "chunk_id": "record-1"}]
        },
    }
    assert EvalRunner._extract_result(result) == ("已核对。", "", 1, ["原件"], ["record-1"])
