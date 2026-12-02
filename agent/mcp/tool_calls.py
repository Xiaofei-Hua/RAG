"""Shared classification for the current model's tool batch."""

from collections import Counter
from collections.abc import Iterator

from langchain_core.messages import AIMessage

RETRIEVAL_TOOL_NAMES = frozenset(
    {
        "rag_retrieve",
        "rag_retriever",
        "rag_search_dense",
        "rag_search_sparse",
    }
)
MAX_TOOL_CALLS = 8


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
