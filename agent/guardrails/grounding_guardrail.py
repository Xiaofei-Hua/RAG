"""
Online grounding guardrail — lightweight NLI hallucination check on the
generation hot path.

Checks all non-trivial claims with bounded work. Unchecked claims remain
visible in the coverage receipt, so a partial check never becomes full trust.

Reliability contract (critical for the hot path):
  - NEVER raises. On any failure (judge down, parse error, timeout) it returns
    ``None`` so the caller falls back to the legacy regex hallucination check.
  - Reuses the shared ``LLMJudge`` singleton (with its own circuit breaker), so
    repeated judge failures degrade gracefully process-wide.
"""

from __future__ import annotations

import asyncio
import os
import re

from agent.guardrails.types import _env_bool
from core.rag_architecture import enabled as rag_enabled
from utils.log_utils import log

__all__ = ["GroundingResult", "GroundingGuardrail", "check_grounding"]


def _strip_structural_headings(answer: str) -> str:
    labels = {
        "原文依据",
        "回答",
        "结论",
        "evidence",
        "answer",
        "conclusion",
        "按记录比较",
        "能否据此判断相同负载下的优劣",
    }
    introductions = {"基于提供的上下文，回答如下：", "根据提供的上下文，回答如下："}
    kept = []
    for line in answer.split("\n"):
        if line.strip() in introductions:
            continue
        match = re.fullmatch(r"#{1,6}[ \t]+(.+)|\*\*(.+)\*\*", line.strip())
        if match:
            label = re.sub(r"^\d+[.、)][ \t]+", "", (match[1] or match[2]).strip())
            if label.endswith((":", "：")):
                label = label[:-1].rstrip()
            if label.casefold() in labels:
                continue
        kept.append(line)
    return "\n".join(kept)


def _online_claims(answer: str) -> list[str]:
    from agent.eval.judge import split_claims

    if rag_enabled("GROUNDING_STRUCTURAL_HEADINGS_ENABLED"):
        try:
            answer = _strip_structural_headings(answer)
        except Exception as exc:
            log.debug("Structural heading filter unavailable: {}", type(exc).__name__)
    return split_claims(answer)


class GroundingResult:
    """Outcome of an online grounding check."""

    def __init__(
        self,
        faithfulness: float | None,
        supported: int = 0,
        total: int = 0,
        unsupported_claims: list[str] | None = None,
        degraded: bool = False,
        reason: str = "",
        judged: int | None = None,
    ):
        self.faithfulness = faithfulness if total else None
        self.supported = supported if total else 0
        self.total = total
        self.unsupported_claims = unsupported_claims or []
        self.reason = reason or ("no_verifiable_claims" if not total else "")
        self.judged = (
            ((total if faithfulness is not None else 0) if judged is None else judged)
            if total
            else 0
        )
        self.unknown = max(0, total - self.judged)
        self.degraded = bool(degraded or self.unknown or not total)
        self.coverage = self.judged / total if total else None

    @property
    def available(self) -> bool:
        """False when the check could not run at all (judge down)."""
        return self.faithfulness is not None

    def to_dict(self) -> dict:
        return {
            "faithfulness": self.faithfulness,
            "supported": self.supported,
            "total": self.total,
            "unsupported_claims": self.unsupported_claims,
            "degraded": self.degraded,
            "reason": self.reason,
            "judged": self.judged,
            "unknown": self.unknown,
            "coverage": self.coverage,
        }


class GroundingGuardrail:
    """
    Lightweight online grounding check reusing the eval LLMJudge.

    Construction is cheap; the judge is the shared singleton (lazy). Use
    ``check_grounding(answer, contexts)`` for the module-level convenience.
    """

    def __init__(
        self,
        judge=None,
        *,
        max_claims: int = 16,
        max_concurrency: int = 2,
        batch_size: int | None = None,
    ):
        if type(max_claims) is not int or not 1 <= max_claims <= 16:
            raise ValueError("max_claims must be an integer between 1 and 16")
        if type(max_concurrency) is not int or not 1 <= max_concurrency <= 2:
            raise ValueError("max_concurrency must be an integer between 1 and 2")
        self._judge = judge
        self.max_claims = max_claims
        self.max_concurrency = max_concurrency
        self._source_mapping = rag_enabled("GROUNDING_SOURCE_MAPPING_ENABLED")
        if batch_size is None:
            value = os.getenv("GROUNDING_BATCH_SIZE", "1")
            batch_size = int(value) if value in {"1", "2", "4"} else 1
        self.batch_size = batch_size if type(batch_size) is int and batch_size in (1, 2, 4) else 1

    def _jobs(self, claims, judge, chunks, evidence):
        """Plan independent checks and keep their slots in the full answer."""
        verdicts = [None] * len(claims)
        compact = getattr(judge, "online_verification", False) is True
        pending = []
        for i, claim in enumerate(claims[: self.max_claims]):
            if self._source_mapping and (compact or self.batch_size == 1):
                try:
                    from agent.guardrails.source_mapping import source_mapping_verdict

                    verdicts[i] = source_mapping_verdict(claim, evidence)
                except Exception as exc:
                    log.debug("Source mapping unavailable: {}", type(exc).__name__)
            if verdicts[i] is None:
                pending.append(i)

        if not pending:
            return verdicts, []

        context_blob = "\n\n".join(f"[片段{i}] {text}" for i, text in chunks)
        jobs = []

        def regular(ids):
            batch = [claims[i] for i in ids]
            name = "entail" if len(batch) == 1 else "entail_many"
            args = (batch[0] if len(batch) == 1 else batch, context_blob)
            jobs.append((ids, name, args))

        size = 8 if compact else self.batch_size
        for start in range(0, len(pending), size):
            ids = pending[start : start + size]
            request = (
                judge.online_request([claims[i] for i in ids], context_blob) if compact else None
            )
            if request is not None:
                jobs.append((ids, "online_entail", request))
            else:
                for pos in range(0, len(ids), self.batch_size):
                    regular(ids[pos : pos + self.batch_size])
        return verdicts, jobs

    @staticmethod
    def _assign(verdicts, ids, value):
        for i, verdict in zip(ids, value if isinstance(value, list) else [value]):
            verdicts[i] = verdict

    @property
    def judge(self):
        if self._judge is None:
            try:
                from agent.eval.judge import get_judge

                self._judge = get_judge()
            except Exception as e:  # noqa: BLE001 - judge is optional
                log.debug(f"GroundingGuardrail: judge unavailable: {e}")
                self._judge = None
        return self._judge

    @staticmethod
    def _unavailable(answer: str, reason: str) -> GroundingResult:
        try:
            total = len(_online_claims(answer))
        except Exception:
            total = 0
        return GroundingResult(None, total=total, judged=0, degraded=True, reason=reason)

    def _prepare(self, answer: str, contexts: list[str], evidence):
        if not _env_bool("GROUNDING_CHECK_ENABLED", True):
            return GroundingResult(None, degraded=True, reason="disabled")
        from models.local_rag_policy import bounded_local_rag

        if bounded_local_rag():
            return GroundingResult(None, degraded=True, reason="bounded_policy")
        claims = _online_claims(answer)
        if not claims:
            return GroundingResult(None, degraded=True, reason="no_verifiable_claims")
        if not any(c.strip() for c in contexts):
            return GroundingResult(None, total=len(claims), degraded=True, reason="empty contexts")
        judge = self.judge
        if judge is None or not judge.available:
            return GroundingResult(
                None, total=len(claims), degraded=True, reason="judge unavailable (circuit open)"
            )
        chunks = [(i, text) for i, c in enumerate(contexts, 1) if (text := c.strip())]
        verdicts, jobs = self._jobs(claims, judge, chunks, evidence)
        return self._result(claims, verdicts) if not jobs else (claims, judge, verdicts, jobs)

    @staticmethod
    def _result(claims: list[str], verdicts: list) -> GroundingResult:
        supported = judged = 0
        unsupported = []
        for claim, verdict in zip(claims, verdicts):
            if isinstance(verdict, asyncio.CancelledError):
                raise verdict
            if isinstance(verdict, Exception) or verdict is None:
                continue
            judged += 1
            if verdict.supported:
                supported += 1
            else:
                unsupported.append(claim)
        return GroundingResult(
            faithfulness=supported / judged if judged else None,
            supported=supported,
            total=len(claims),
            judged=judged,
            unsupported_claims=unsupported,
            reason=f"{supported}/{judged} claims grounded",
        )

    def check(self, answer: str, contexts: list[str], *, evidence=None) -> GroundingResult:
        """Check bounded claims; unavailable evidence is never a perfect score."""
        try:
            prepared = self._prepare(answer, contexts, evidence)
            if isinstance(prepared, GroundingResult):
                return prepared
            claims, judge, verdicts, jobs = prepared
            for ids, name, args in jobs:
                try:
                    if name == "entail":
                        value = judge.entail(*args)
                    elif name == "entail_many":
                        value = judge.entail_many(*args)
                    else:
                        value = judge.online_entail(*args)
                    self._assign(verdicts, ids, value)
                except Exception as exc:
                    log.debug("Grounding batch unavailable: {}", type(exc).__name__)
            return self._result(claims, verdicts)
        except Exception as exc:
            log.warning(f"GroundingGuardrail check failed: {type(exc).__name__}")
            return self._unavailable(answer, f"error: {type(exc).__name__}")

    async def acheck(self, answer: str, contexts: list[str], *, evidence=None) -> GroundingResult:
        """Check bounded claims concurrently, preserving cancellation ownership."""
        try:
            prepared = self._prepare(answer, contexts, evidence)
            if isinstance(prepared, GroundingResult):
                return prepared
            claims, judge, verdicts, jobs = prepared
            semaphore = asyncio.Semaphore(self.max_concurrency)

            async def entail(ids, name, args):
                async with semaphore:
                    if name == "entail":
                        value = await judge.aentail(*args)
                    elif name == "entail_many":
                        value = await judge.aentail_many(*args)
                    else:
                        value = await judge.aonline_entail(*args)
                    self._assign(verdicts, ids, value)

            results = await asyncio.gather(*(entail(*job) for job in jobs), return_exceptions=True)
            for result in results:
                if isinstance(result, asyncio.CancelledError):
                    raise result
            return self._result(claims, verdicts)
        except Exception as exc:
            log.warning(f"GroundingGuardrail acheck failed: {type(exc).__name__}")
            return self._unavailable(answer, f"error: {type(exc).__name__}")


_guardrail: GroundingGuardrail | None = None


def check_grounding(answer: str, contexts: list[str], *, evidence=None) -> GroundingResult:
    """Module-level convenience: check grounding via the shared guardrail."""
    global _guardrail
    if _guardrail is None:
        _guardrail = GroundingGuardrail()
    return _guardrail.check(
        answer, contexts, **({"evidence": evidence} if evidence is not None else {})
    )


async def acheck_grounding(answer: str, contexts: list[str], *, evidence=None) -> GroundingResult:
    """Async module-level convenience: concurrent grounding check."""
    global _guardrail
    if _guardrail is None:
        _guardrail = GroundingGuardrail()
    return await _guardrail.acheck(
        answer, contexts, **({"evidence": evidence} if evidence is not None else {})
    )
