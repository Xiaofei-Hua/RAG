"""Check the public answer and actual tool messages for document-dependent arithmetic."""

import re
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage

pytest_plugins = ["test_audit_tool_api"]

CASES = [
    (
        "Read the patchwork guide for the stitches per strip and its finishing method, "
        "then use the calculator for 9 strips.",
        "stitch-guide.md",
        "Each strip uses 7 stitches. Finish with a loop",
        9,
        7,
    ),
    (
        "查阅《拓印册.md》里每张样片配多少张衬纸，然后使用计算器计算 8 张样片的用纸量。",
        "拓印册.md",
        "每张样片配 11 张衬纸",
        8,
        11,
    ),
    (
        "Consulta el manual de cerámica para los soportes por placa, y usa la calculadora para 5 placas.",
        "ceramica.md",
        "Cada placa usa 4 soportes",
        5,
        4,
    ),
]
REFUSAL = "The reference contains no authorization to calculate this result."


@pytest.fixture
def run_lookup(tool_chat, monkeypatch):
    from agent.skills.tools.skill import ToolsSkill
    from core.intent.classifier import IntentResult

    monkeypatch.setenv("PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED", "true")
    monkeypatch.setattr(
        "core.intent.classifier.get_intent_classifier",
        lambda: SimpleNamespace(
            aclassify=AsyncMock(return_value=IntentResult(intent="rag_query", confidence=0.9))
        ),
    )
    observed = []
    tool_chat.harness.lifecycle.on_after_skill(
        lambda _skill, _context, result: observed.extend(result.messages),
        name="capture_actual_messages",
    )

    def run(case, outcome="success"):
        question, source, fact, count, per_item = case
        expression = "1/0" if outcome == "error" else f"{count} * {per_item}"
        tool_chat.documents.append(
            Document(page_content=fact + ".", metadata={"source": source, "rerank_score": 4.0})
        )

        async def plan(messages):
            assert fact in messages[-1].content and str(count) in messages[-1].content
            return AIMessage(
                content="",
                tool_calls=[
                    {"name": "calculator", "id": "batch-total", "args": {"expression": expression}}
                ],
            )

        agent = tool_chat.harness.registry.require("agent")
        monkeypatch.setattr(agent, "document_tool_model", lambda _: SimpleNamespace(ainvoke=plan))
        if outcome in {"empty", "wrong_id"}:
            execute = ToolsSkill._call

            def change_receipt(self, call, position, unique):
                reply = execute(self, call, position, unique)
                if call["name"] == "calculator":
                    change = {"content": ""} if outcome == "empty" else {"tool_call_id": "old-call"}
                    return reply.model_copy(update=change)
                return reply

            monkeypatch.setattr(ToolsSkill, "_call", change_receipt)

        async def draft(values):
            inputs = values["question"] + values["context"]
            if re.search(r"calculat(or|ion)|calculadora|计算器", inputs, re.I):
                yield REFUSAL
            else:
                assert fact in values["context"]
                yield fact + " [证据1]."

        tool_chat.harness.registry.require("generate")._chain = SimpleNamespace(astream=draft)
        response = tool_chat.client.post(
            "/api/chat", json={"message": question, "mode": "thinking"}
        )
        assert response.status_code == 200
        return response.json(), observed

    return run


@pytest.mark.parametrize("case", CASES, ids=["English", "Chinese", "Spanish"])
def test_verified_execution_with_document_fact_reaches_the_public_answer(run_lookup, case):
    data, messages = run_lookup(case)
    _, source, fact, count, per_item = case
    planned = next(
        call
        for m in messages
        if isinstance(m, AIMessage)
        for call in m.tool_calls
        if call["name"] == "calculator"
    )
    receipt = next(
        m for m in messages if isinstance(m, ToolMessage) and m.tool_call_id == planned["id"]
    )
    assert planned["args"]["expression"] == f"{count} * {per_item}"
    assert receipt.name == "calculator" and receipt.status == "success"
    assert receipt.content == str(count * per_item)
    assert [item["source"] for item in data["sources"]] == [source, "tool:calculator"]
    answer = data["response"]
    assert REFUSAL not in answer
    assert fact in answer and "[证据1]" in answer
    assert re.search(rf"{count}\s*[*×]\s*{per_item}", answer)
    assert receipt.content in answer and "[证据2]" in answer


@pytest.mark.parametrize("outcome", ["error", "empty", "wrong_id"])
def test_unusable_execution_receipt_keeps_the_fact_and_reports_incompletion(run_lookup, outcome):
    case = CASES[0]
    data, messages = run_lookup(case, outcome)
    planned = next(
        call
        for m in messages
        if isinstance(m, AIMessage)
        for call in m.tool_calls
        if call["name"] == "calculator"
    )
    receipt = next(m for m in messages if isinstance(m, ToolMessage) and m.name == "calculator")
    if outcome == "error":
        assert receipt.status == "error"
    elif outcome == "empty":
        assert not receipt.content
    else:
        assert receipt.tool_call_id != planned["id"]
    answer = data["response"]
    assert [s["source"] for s in data["sources"]] == [case[1]]
    assert case[2] in answer and "calculator" in answer.lower()
    assert re.search(r"could not|unable|not completed", answer, re.I)
    assert "63" not in answer and "[证据2]" not in answer


def test_multiple_tools_and_retrieval_keep_the_original_request_and_sources(tool_chat, run_lookup):
    question = "Report both instrument readings and describe the log entry."
    tool_chat.documents.append(
        Document(
            page_content="The notebook marks the dial in blue.", metadata={"source": "dial.md"}
        )
    )
    tool_chat.calls.extend(
        [
            {"name": "rag_retrieve", "args": {"query": "dial mark"}, "id": "dial-source"},
            {"name": "calculator", "args": {"expression": "80+3"}, "id": "first-reading"},
            {"name": "calculator", "args": {"expression": "300-9"}, "id": "second-reading"},
        ]
    )
    drafts = []

    async def draft(values):
        drafts.append(values)
        yield "The blue dial [证据1] has readings 83 [证据2] and 291 [证据3]."

    tool_chat.harness.registry.require("generate")._chain = SimpleNamespace(astream=draft)
    response = tool_chat.client.post("/api/chat", json={"message": question, "mode": "thinking"})
    assert response.status_code == 200
    data = response.json()
    assert len(drafts) == 1 and question in drafts[0]["question"]
    assert all(text in drafts[0]["context"] for text in ["dial in blue", "83", "291"])
    assert "83 [证据2]" in data["response"] and "291 [证据3]" in data["response"]
    assert [s["source"] for s in data["sources"]] == [
        "dial.md",
        "tool:calculator",
        "tool:calculator",
    ]
