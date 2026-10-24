"""Public correction proposals and authenticated publishing/management."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator

from api.routers.admin import require_admin

router = APIRouter(prefix="/corrections")


class CorrectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=2000)
    match_question: str = Field("", max_length=2000)
    original_answer: str = Field("", max_length=6000)
    corrected_answer: str = Field(min_length=1, max_length=6000)
    reason: str = Field("", max_length=1000)
    reference: str = Field("", max_length=1000)
    version: str = Field("", max_length=100)
    session_id: str = Field("", max_length=200)
    message_id: str = Field("", max_length=200)
    trace_id: str = Field("", max_length=200)
    filter_expr: str | None = Field(None, max_length=4096)

    @field_validator("question", "corrected_answer")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Text must not be blank")
        return value


class CorrectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: int = Field(ge=1)
    status: Literal["pending", "active", "disabled"] | None = None
    question: str | None = Field(None, min_length=1, max_length=2000)
    match_question: str | None = Field(None, min_length=1, max_length=2000)
    original_answer: str | None = Field(None, max_length=6000)
    corrected_answer: str | None = Field(None, min_length=1, max_length=6000)
    reason: str | None = Field(None, max_length=1000)
    reference: str | None = Field(None, max_length=1000)
    version: str | None = Field(None, max_length=100)


def resolve_origin(data: dict) -> dict:
    from agent.eval.inference_store import get_inference_store

    trace_id, message_id = data.get("trace_id"), data.get("message_id")
    if not trace_id and not message_id:
        return data
    store = get_inference_store()
    record = store.get(trace_id) if trace_id else None
    if record is None and message_id:
        record = store.get_by_message(message_id)
    if record is not None:
        if data.get("session_id") != record.session_id or (
            message_id and message_id != record.message_id
        ):
            raise ValueError("Correction message does not belong to the supplied session")
        data = {**data, "question": record.query, "original_answer": record.answer}
    return data


async def _call(operation):
    from agent.feedback.corrections import CorrectionConflict

    try:
        return await asyncio.to_thread(operation)
    except CorrectionConflict:
        raise HTTPException(409, "纠错已被修改，请刷新后重试") from None
    except KeyError:
        raise HTTPException(404, "纠错不存在") from None
    except ValueError:
        raise HTTPException(422, "请检查问题、正确答案、适用范围和版本") from None
    except Exception:
        raise HTTPException(503, "纠错服务暂不可用，请稍后重试") from None


def _create(request: CorrectionRequest, active: bool):
    from agent.feedback.corrections import get_correction_store, scope_key
    from core.prompts.domain_profile import get_active_profile

    data = resolve_origin(request.model_dump())
    record, created = get_correction_store().create_once(
        data,
        profile=get_active_profile().name,
        scope=scope_key(request.filter_expr),
        active=active,
    )
    if created:
        try:
            from agent.eval.flywheel import on_negative_feedback
            from agent.feedback.collector import get_feedback_collector
            from agent.feedback.types import FeedbackEntry, FeedbackType

            get_feedback_collector().record(
                FeedbackEntry(
                    id=record["id"],
                    session_id=record["session_id"],
                    message_id=record["message_id"],
                    feedback_type=FeedbackType.CORRECTION,
                    content=record["reason"],
                    original_answer=record["original_answer"],
                    corrected_answer=record["corrected_answer"],
                )
            )
            on_negative_feedback(
                trace_id=request.trace_id,
                message_id=request.message_id,
                feedback_type="correction",
                corrected_answer=record["corrected_answer"],
            )
        except Exception as exc:
            from utils.log_utils import log

            log.warning("Correction feedback side effect unavailable: {}", type(exc).__name__)
    return record


@router.post("")
async def propose(request: CorrectionRequest):
    return await _call(lambda: _create(request, False))


@router.post("/publish")
async def publish(request: CorrectionRequest, _: None = Depends(require_admin)):
    return await _call(lambda: _create(request, True))


@router.get("")
async def list_corrections(
    search: str = Query("", max_length=200),
    status: Literal["", "pending", "active", "disabled"] = "",
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: None = Depends(require_admin),
):
    from agent.feedback.corrections import get_correction_store
    from core.prompts.domain_profile import get_active_profile

    return await _call(
        lambda: get_correction_store().list(
            profile=get_active_profile().name,
            search=search,
            status=status,
            limit=limit,
            offset=offset,
        )
    )


@router.patch("/{record_id}")
async def update_correction(
    record_id: str,
    request: CorrectionUpdate,
    _: None = Depends(require_admin),
):
    from agent.feedback.corrections import get_correction_store
    from core.prompts.domain_profile import get_active_profile

    changes = request.model_dump(exclude={"expected_revision"}, exclude_none=True)
    return await _call(
        lambda: get_correction_store().update(
            record_id,
            request.expected_revision,
            changes,
            profile=get_active_profile().name,
        )
    )


@router.get("/{record_id}/history")
async def correction_history(record_id: str, _: None = Depends(require_admin)):
    from agent.feedback.corrections import get_correction_store
    from core.prompts.domain_profile import get_active_profile

    history = await _call(
        lambda: get_correction_store().history(
            record_id,
            profile=get_active_profile().name,
        )
    )
    return {"history": history}
