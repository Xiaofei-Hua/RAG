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

from utils.log_utils import log

__all__ = ["GroundingResult", "GroundingGuardrail", "check_grounding"]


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

    def __init__(self, judge=None, *, max_claims: int = 16, max_concurrency: int = 2):
        if type(max_claims) is not int or not 1 <= max_claims <= 16:
            raise ValueError("max_claims must be an integer between 1 and 16")
        if type(max_concurrency) is not int or not 1 <= max_concurrency <= 2:
            raise ValueError("max_concurrency must be an integer between 1 and 2")
        self._judge = judge
        self.max_claims = max_claims
        self.max_concurrency = max_concurrency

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
            from agent.eval.judge import split_claims

            total = len(split_claims(answer))
        except Exception:
            total = 0
        return GroundingResult(None, total=total, judged=0, degraded=True, reason=reason)

    def _prepare(self, answer: str, contexts: list[str]):
        from agent.eval.judge import split_claims

        claims = split_claims(answer)
        if not claims:
            return GroundingResult(None, degraded=True, reason="no_verifiable_claims")
        if not any(c.strip() for c in contexts):
            return self._unavailable(answer, "empty contexts")
        judge = self.judge
        if judge is None or not judge.available:
            return self._unavailable(answer, "judge unavailable (circuit open)")
        context_blob = "\n\n".join(
            f"[片段{i + 1}] {c.strip()}" for i, c in enumerate(contexts) if c.strip()
        )
        return claims, judge, context_blob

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

    def check(self, answer: str, contexts: list[str]) -> GroundingResult:
        """Check bounded claims; unavailable evidence is never a perfect score."""
        try:
            prepared = self._prepare(answer, contexts)
            if isinstance(prepared, GroundingResult):
                return prepared
            claims, judge, context_blob = prepared
            verdicts = []
            for claim in claims[: self.max_claims]:
                try:
                    verdicts.append(judge.entail(claim, context_blob))
                except Exception:
                    verdicts.append(None)
            return self._result(claims, verdicts)
        except Exception as exc:
            log.warning(f"GroundingGuardrail check failed: {type(exc).__name__}")
            return self._unavailable(answer, f"error: {type(exc).__name__}")

    async def acheck(self, answer: str, contexts: list[str]) -> GroundingResult:
        """Check bounded claims concurrently, preserving cancellation ownership."""
        try:
            prepared = self._prepare(answer, contexts)
            if isinstance(prepared, GroundingResult):
                return prepared
            claims, judge, context_blob = prepared
            semaphore = asyncio.Semaphore(self.max_concurrency)

            async def entail(claim):
                async with semaphore:
                    return await judge.aentail(claim, context_blob)

            verdicts = await asyncio.gather(
                *(entail(claim) for claim in claims[: self.max_claims]),
                return_exceptions=True,
            )
            return self._result(claims, verdicts)
        except Exception as exc:
            log.warning(f"GroundingGuardrail acheck failed: {type(exc).__name__}")
            return self._unavailable(answer, f"error: {type(exc).__name__}")


_guardrail: GroundingGuardrail | None = None


def check_grounding(answer: str, contexts: list[str]) -> GroundingResult:
    """Module-level convenience: check grounding via the shared guardrail."""
    global _guardrail
    if _guardrail is None:
        _guardrail = GroundingGuardrail()
    return _guardrail.check(answer, contexts)


async def acheck_grounding(answer: str, contexts: list[str]) -> GroundingResult:
    """Async module-level convenience: concurrent grounding check."""
    global _guardrail
    if _guardrail is None:
        _guardrail = GroundingGuardrail()
    return await _guardrail.acheck(answer, contexts)
