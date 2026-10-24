"""
Chat Schemas for Enterprise RAG Platform

Pydantic models for chat-related API requests and responses.
"""

from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceDocument(BaseModel):
    """Versioned, bounded citation shared by JSON, SSE and history."""

    content: str = Field(max_length=4000)
    source: str | None = None
    title: str | None = None
    score: float | None = None
    retrieval_score: float | None = None
    rerank_score: float | None = None
    rerank_applied: bool = False
    document_id: str | None = Field(None, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    ingestion_generation: str | None = Field(None, max_length=256)
    file_hash: str | None = Field(None, pattern=r"^[a-f0-9]{64}$")
    chunk_id: str | None = Field(None, max_length=256)
    page: int | None = Field(None, gt=0, strict=True)
    section: str | None = Field(None, max_length=500)
    original_available: bool = False


class ChatMessage(BaseModel):
    """Single chat message."""

    role: str = Field(..., description="Message role: user, assistant, or system")
    content: str = Field(..., description="Message content")
    sources: list[SourceDocument] = Field(default_factory=list)


class ChatRequest(BaseModel):
    """Chat request model."""

    message: str = Field(..., description="User message", min_length=1)
    session_id: str | None = Field(None, description="Session ID for conversation continuity")
    stream: bool = Field(False, description="Enable streaming response")
    include_sources: bool = Field(True, description="Include source documents in response")
    mode: Literal["thinking", "fast"] = Field(
        "thinking",
        description="Response mode: 'thinking' uses full graph pipeline, 'fast' uses direct retrieval + generation",
    )


class ChatResponse(BaseModel):
    """Chat response model."""

    response: str = Field(..., description="Assistant response")
    session_id: str = Field(..., description="Session ID")
    intent: str = Field(..., description="Detected intent")
    sources: list[SourceDocument] = Field(default_factory=list, description="Source documents")
    processing_time_ms: float = Field(..., description="Processing time in milliseconds")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class ChatHistoryResponse(BaseModel):
    """Chat history response."""

    session_id: str
    messages: list[ChatMessage]
    total_messages: int
