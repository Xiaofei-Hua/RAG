"""Shared classification for the current model's tool batch."""

import re
from collections import Counter
from collections.abc import Iterator

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

RETRIEVAL_TOOL_NAMES = frozenset(
    {
        "rag_retrieve",
        "rag_retriever",
        "rag_search_dense",
        "rag_search_sparse",
    }
)
MAX_TOOL_CALLS = 8
UTILITY_TOOLS = frozenset({"calculator", "unit_convert"})

_LOOKUP = re.compile(
    r"^\s*(?:(?:请|麻烦|先|帮我)\s*)*(?:阅读|读|查|看|从|根据|依据|按照|用|核对|检索)|"
    r"^\s*(?:(?:(?:can|could|would) you|please|first|por favor)\s+)*"
    r"(?:read|look up|check|find|consult|review|use|using|according to|based on|what|which|how|"
    r"consulta|lee|revisa|busca|según)\b",
    re.I,
)
_DOCUMENT = re.compile(
    r"《[^》]+》|[\w.-]+\.(?:txt|md|pdf|docx?|xlsx?|csv)\b|文档|文件|手册|指南|原件|档案|记录表|"
    r"\b(?:documento?s?|files?|manual(?:es|s)?|handbooks?|guides?|charts?|reports?|"
    r"informes?|fichas?|archivos?|registros?|instructions?)\b",
    re.I,
)
_QUOTES = re.compile(r""""[^"]*"|“[^”]*”|‘[^’]*’|(?<!\w)'[^']*'(?!\w)|《[^》]+》|`[^`]*`""")
_NEXT_CLAUSE = re.compile(
    r"(?:[，,。.!?！？;；]\s*)?(?:\b(?:and(?:\s+then)?|then|y(?:\s+luego)?|después)\s+|"
    r"然后|随后|接着|并且|并|再)|[，,。.!?！？;；]\s*",
    re.I,
)
_POLITE = re.compile(r"^(?:(?:请|帮我|实际|务必|麻烦|please\b|actually\b|por favor\b)\s*)+", re.I)
_USE_TOOL = re.compile(
    r"^(?:调用|使用|用|利用|(?:use|call|invoke|run|usa|utiliza|utilice)\s+)"
    r"(?:(?:the|a|el|la)\s+)?(?:(计算器|calculator\b|calculadora\b)|"
    r"(单位换算(?:工具|器)|unit_convert\b|unit converter\b|conversor de unidades\b))",
    re.I,
)
_WRITE = re.compile(
    r"^(?:(?:(?:把|将).{0,64}?)?(?:登记|记录|录入|添加|记入|加入|写入|更新|上传|提交|发[送至给到]|预约|安排)|"
    r"(?:add|write|record|log|create|schedule|book|post|send|email|update|upload|submit|"
    r"añade|agrega|registra|crea|programa|envía|actualiza|publica)\b)",
    re.I,
)
_DESTINATION = re.compile(
    r"日历|日程|工单|表格|数据库|邮箱|邮件|看板|任务清单|群聊|共享盘|"
    r"\b(?:calendars?|spreadsheets?|tickets?|tracker|database|email|mail|inbox|"
    r"slack|board|calendario|hoja de cálculo|correo|tablero)\b",
    re.I,
)


def document_action(question: str) -> dict | None:
    """Separate an explicitly requested follow-on action from its document lookup."""
    if not isinstance(question, str) or not _LOOKUP.match(question):
        return None
    masked = _QUOTES.sub(lambda m: " " * len(m[0]), question)
    for boundary in _NEXT_CLAUSE.finditer(masked):
        command = _POLITE.sub("", masked[boundary.end() :].lstrip())
        utility = _USE_TOOL.match(command)
        if utility or (_WRITE.match(command) and _DESTINATION.search(command)):
            query = question[: boundary.start()].strip()
            if not _DOCUMENT.search(query):
                continue
            tool = ("calculator" if utility[1] else "unit_convert") if utility else None
            return {"query": query, "action": question[boundary.end() :].strip(), "tool": tool}
    return None


def _paired_document_call(context):
    plan = context.shared_state.get("document_action") or {}
    expected = plan.get("retrieval_id")
    if not expected:
        return None
    paired = False
    for message in reversed(context.messages):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, ToolMessage) and message.tool_call_id == expected:
            paired = message.status == "success"
        if paired and isinstance(message, AIMessage):
            for call in message.tool_calls:
                if call["id"] == expected and call["name"] in RETRIEVAL_TOOL_NAMES:
                    return call
    return None


def needs_document_tool(context) -> bool:
    """Continue an accepted lookup only for the available utility the user requested."""
    shared = context.shared_state
    plan = shared.get("document_action") or {}
    diagnostics = shared.get("retrieval_diagnostics") or {}
    return bool(
        plan.get("tool") in UTILITY_TOOLS
        and plan.get("available") is True
        and diagnostics.get("state") == "accept"
        and diagnostics.get("should_generate") is True
        and shared.get("retrieval_evidence")
        and _paired_document_call(context)
    )


def evidence_tool_calls(context) -> list[dict]:
    """Keep the matched source call when its dependent utility forms a second batch."""
    calls = current_tool_calls(context.messages)
    plan = context.shared_state.get("document_action") or {}
    if len(calls) == 1 and calls[0]["name"] == plan.get("tool"):
        source = _paired_document_call(context)
        if source:
            return [source, *calls]
    return calls


def current_tool_calls(messages: list) -> list[dict]:
    """Return calls from the most recent assistant turn only."""
    for message in reversed(messages):
        if isinstance(message, AIMessage):
            return list(message.tool_calls or [])
    return []


def selected_tool_calls(messages: list, *, retrieval: bool) -> Iterator[tuple[dict, int, bool]]:
    """Select calls while keeping the positions and duplicate IDs of the complete tool batch."""
    calls = current_tool_calls(messages)
    counts = Counter(call["id"] for call in calls)
    return (
        (call, position, counts[call["id"]] == 1)
        for position, call in enumerate(calls)
        if (call["name"] in RETRIEVAL_TOOL_NAMES) == retrieval
    )


def retained_calculation(context, evidence):
    """Return an observed operation only when this turn and its final evidence agree."""
    plan = context.shared_state.get("document_action") or {}
    if plan.get("tool") != "calculator" or not plan.get("available") or len(evidence) < 2:
        return None
    if re.search(
        r"\b(?:then|also|después)\b|然后|随后|再(?:帮|把|用|发)", plan.get("action", ""), re.I
    ):
        return None
    calls = evidence_tool_calls(context)
    if (
        len(calls) != 2
        or calls[0]["id"] != plan.get("retrieval_id")
        or calls[1]["name"] != "calculator"
    ):
        return None
    call = calls[1]
    expression = call["args"].get("expression")
    if not isinstance(expression, str) or not re.fullmatch(r"[0-9+*/%(). \-]{1,96}", expression):
        return None
    tool = evidence[-1]
    value = tool["content"]
    if (
        tool["source"] != "tool:calculator"
        or tool["metadata"].get("tool_call_id") != call["id"]
        or not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?", value)
        or any(
            item["metadata"].get("tool_call_id")
            or item["metadata"].get("correction_id")
            or item["metadata"].get("is_memory")
            for item in evidence[:-1]
        )
    ):
        return None
    replies = []
    for message in reversed(context.messages):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, ToolMessage) and message.tool_call_id == call["id"]:
            replies.append(message)
    if (
        len(replies) == 1
        and replies[0].status == "success"
        and replies[0].name == "calculator"
        and replies[0].content == value
    ):
        action = _POLITE.sub("", plan["action"].lstrip())
        requested = _USE_TOOL.match(action)
        return expression.strip(), value, action[requested.end() :].strip() if requested else ""
    return None
