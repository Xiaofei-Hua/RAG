"""
Sessions Router for Enterprise RAG Platform

Handles session management endpoints.
"""

from __future__ import annotations

from contextlib import contextmanager

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from utils.log_utils import log

router = APIRouter()


class SessionInfo(BaseModel):
    """Session information model."""

    session_id: str
    message_count: int | None
    title: str = ""
    created_at: float | None = None
    last_active: float | None = None


class SessionListResponse(BaseModel):
    """Session list response."""

    sessions: list[SessionInfo]
    total: int
    complete: bool = True
    degraded: bool = False
    backend: str = "legacy"


class SessionCreateResponse(BaseModel):
    """Session creation response."""

    session_id: str
    message: str


async def get_session_memory():
    """Get session memory instance."""
    from core.memory.redis_memory import get_session_memory

    return get_session_memory()


@contextmanager
def session_operation(action):
    try:
        yield
    except HTTPException:
        raise
    except Exception as exc:
        log.error("Failed to {}: {}", action, type(exc).__name__)
        raise HTTPException(500, "服务暂时不可用，请稍后重试")


async def clear_session_record(memory, session_id, *, deleted):
    with session_operation("delete session" if deleted else "clear session"):
        if not await memory.clear_session(session_id):
            raise HTTPException(503, "会话删除未完成，请稍后重试")
        state = "deleted" if deleted else "cleared"
        return {"status": "success", "message": f"Session {session_id} {state}"}


@router.post("", response_model=SessionCreateResponse)
async def create_session():
    """Create a new session."""
    import uuid

    session_id = str(uuid.uuid4())

    return SessionCreateResponse(
        session_id=session_id,
        message="Session created successfully",
    )


@router.get("", response_model=SessionListResponse)
async def list_sessions(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=200),
    session_memory=Depends(get_session_memory),
):
    """List all active sessions."""
    with session_operation("list sessions"):
        if callable(getattr(session_memory, "read_session_list", None)):
            result = await session_memory.read_session_list(skip, limit)
            if not result.available:
                raise HTTPException(status_code=503, detail="会话列表暂时不可用，请稍后重试")
            sessions, total = result.sessions, result.total
            coverage = {
                "complete": result.complete,
                "degraded": result.degraded,
                "backend": result.backend,
            }
        else:
            sessions, total = await session_memory.list_sessions(skip, limit)
            coverage = {}
        return SessionListResponse(
            sessions=[SessionInfo.model_validate({"message_count": 0, **row}) for row in sessions],
            total=total,
            **coverage,
        )


@router.get("/{session_id}", response_model=SessionInfo)
async def get_session(
    session_id: str,
    session_memory=Depends(get_session_memory),
):
    """Get session details."""
    with session_operation("get session"):
        info = await session_memory.get_session_info(session_id)

        if not info.get("exists", False):
            raise HTTPException(status_code=404, detail="Session not found")

        return SessionInfo(
            session_id=session_id,
            message_count=info.get("message_count", 0),
        )


@router.post("/{session_id}/extend")
async def extend_session(
    session_id: str,
    session_memory=Depends(get_session_memory),
):
    """Refresh a session's last-active timestamp."""
    with session_operation("extend session"):
        if not await session_memory.session_exists(session_id):
            raise HTTPException(status_code=404, detail="Session not found")
        await session_memory.register_session(session_id)
        return {"status": "success", "message": f"Session {session_id} extended"}


@router.delete("/{session_id}")
async def delete_session(
    session_id: str,
    session_memory=Depends(get_session_memory),
):
    """Delete a session and its history."""
    return await clear_session_record(session_memory, session_id, deleted=True)
