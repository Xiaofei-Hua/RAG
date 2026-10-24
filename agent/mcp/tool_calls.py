"""Shared classification for the current model's tool batch."""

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
