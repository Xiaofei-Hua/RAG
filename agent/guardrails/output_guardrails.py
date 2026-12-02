from __future__ import annotations

import re

from agent.guardrails.prompts import SAFETY_DISCLAIMER
from agent.guardrails.types import GuardrailAction, GuardrailConfig, GuardrailResult
from utils.log_utils import log


class OutputGuardrail:
    """Validates and post-processes agent responses before they reach the user."""

    def __init__(self, config: GuardrailConfig | None = None):
        self._config = config or GuardrailConfig()

    # ------------------------------------------------------------------
    # Individual checks
    # ------------------------------------------------------------------

    def _check_safety_disclaimer(self, answer: str) -> GuardrailResult:
        """Ensure the answer carries a safety disclaimer when appropriate."""
        if not self._config.enable_safety_check:
            return GuardrailResult(action=GuardrailAction.ALLOW)

        # If the answer already mentions risk or a safety note, it is fine.
        if "风险" in answer or "安全提示" in answer or "仅供参考" in answer:
            return GuardrailResult(action=GuardrailAction.ALLOW)

        # Append the disclaimer via SANITIZE.
        return GuardrailResult(
            action=GuardrailAction.SANITIZE,
            reason="缺少安全免责声明",
            sanitized_content=answer + SAFETY_DISCLAIMER,
            confidence=1.0,
        )

    def _check_structure(self, answer: str) -> GuardrailResult:
        """Add the profile hint when an answer omits its opening or closing sections."""
        if not self._config.enable_structure_check:
            return GuardrailResult(action=GuardrailAction.ALLOW)
        from core.prompts.domain_profile import get_active_profile

        profile = get_active_profile()
        sections = profile.section_template
        if not sections or len(answer) <= 50:
            return GuardrailResult(action=GuardrailAction.ALLOW)
        opening = any(s in answer for s in sections[:2])
        ending = any(s in answer for s in sections[-2:])
        if (opening and ending) or not profile.structure_hint:
            return GuardrailResult(action=GuardrailAction.ALLOW)
        return GuardrailResult(
            action=GuardrailAction.SANITIZE,
            reason="回答疑似被截断(缺少末段结构)" if opening else "回答缺少结构化内容",
            sanitized_content=answer + profile.structure_hint,
            confidence=0.7 if opening else 0.8,
        )

    def _check_hallucination(
        self,
        answer: str,
        sources: list[str] | None = None,
        contexts: list[str] | None = None,
        cached_faith: float | None = None,
        grounding_assessment: dict | None = None,
        numbered_evidence: bool = False,
    ) -> GuardrailResult:
        """Use available grounding receipts, then check source references on fallback."""
        if not self._config.enable_hallucination_check:
            return GuardrailResult(action=GuardrailAction.ALLOW)

        # --- Mode 1: semantic grounding (NLI) ---
        assessment = grounding_assessment
        if self._config.enable_grounding_check and (
            contexts or cached_faith is not None or assessment is not None
        ):
            try:
                # Use the cached verdict when available; otherwise compute it.
                supported = total = None
                if assessment is not None:
                    faith = assessment.get("raw_score")
                    meta = {"grounding": dict(assessment)}
                    partial = self._partial_grounding_result(answer, assessment)
                    if partial is not None:
                        return partial
                    if faith is None or assessment.get("degraded"):
                        raise RuntimeError("grounding incomplete")
                elif cached_faith is not None:
                    faith = cached_faith
                    meta = {"grounding": {"faithfulness": faith, "cached": True}}
                else:
                    from agent.guardrails.grounding_guardrail import check_grounding

                    result = check_grounding(answer, contexts or [])
                    assessment = {
                        "raw_score": result.faithfulness,
                        "total": result.total,
                        "judged": getattr(result, "judged", result.total),
                        "unknown": getattr(result, "unknown", 0),
                        "coverage": getattr(result, "coverage", None),
                        "degraded": result.degraded,
                    }
                    partial = self._partial_grounding_result(answer, assessment)
                    if partial is not None:
                        return partial
                    if not result.available:
                        # judge unavailable — fall through to regex.
                        raise RuntimeError("grounding degraded")
                    faith = result.faithfulness
                    supported, total = result.supported, result.total
                    meta = {"grounding": result.to_dict()}

                if faith <= self._config.grounding_escalate_threshold:
                    # Fully unsupported hard claims — escalate.
                    detail = f" ({supported}/{total} grounded)" if supported is not None else ""
                    return GuardrailResult(
                        action=GuardrailAction.ESCALATE,
                        reason=(f"答案硬声明未经检索内容支持 (faithfulness={faith:.2f}{detail})"),
                        confidence=0.8,
                        metadata=meta,
                    )
                if faith < self._config.grounding_threshold:
                    # Partially unsupported — append a caveat.
                    caveat = (
                        "\n\n> ⚠️ 提示：本回答部分结论未经知识库直接验证，请核对原始资料后再行决策。"
                    )
                    return GuardrailResult(
                        action=GuardrailAction.SANITIZE,
                        reason=(f"部分硬声明未经支持 (faithfulness={faith:.2f})"),
                        sanitized_content=answer + caveat,
                        confidence=0.7,
                        metadata=meta,
                    )
                # Well grounded.
                return GuardrailResult(
                    action=GuardrailAction.ALLOW,
                    metadata=meta,
                )
            except Exception as e:  # noqa: BLE001 - never block on grounding
                log.debug(
                    "Grounding check unavailable, falling back to regex: {}", type(e).__name__
                )

        result = self._check_source_references(answer, sources, numbered_evidence=numbered_evidence)
        if assessment is not None:
            result.metadata["grounding"] = dict(assessment)
            if assessment.get("degraded") and result.action == GuardrailAction.ALLOW:
                result.action = GuardrailAction.SANITIZE
                result.sanitized_content = (
                    answer + "\n\n> 提示：声明尚未完成依据核验，请核对原始资料。"
                )
        return result

    def _partial_grounding_result(self, answer: str, assessment: dict) -> GuardrailResult | None:
        if not assessment.get("degraded") or not assessment.get("judged"):
            return None
        faith = assessment.get("raw_score")
        meta = {"grounding": dict(assessment)}
        if faith is not None and faith <= self._config.grounding_escalate_threshold:
            return GuardrailResult(
                action=GuardrailAction.ESCALATE,
                reason=f"已评估声明未经支持；另有 {assessment.get('unknown', 0)} 条尚未核验",
                confidence=0.8,
                metadata=meta,
            )
        return GuardrailResult(
            action=GuardrailAction.SANITIZE,
            reason="grounding coverage incomplete",
            sanitized_content=answer + "\n\n> 提示：部分声明尚未完成依据核验，请核对原始资料。",
            confidence=0.7,
            metadata=meta,
        )

    @staticmethod
    def _check_source_references(
        answer: str, sources: list[str] | None, *, numbered_evidence: bool = False
    ) -> GuardrailResult:
        # --- Mode 2: legacy regex check (fallback) ---
        # If no sources provided, we cannot verify -- allow through.
        if not sources:
            return GuardrailResult(action=GuardrailAction.ALLOW)

        # Extract the "依据来源" / "参考" / "引用" section from the answer.
        source_section = ""
        for marker in ("依据来源", "参考来源", "参考资料", "引用"):
            idx = answer.find(marker)
            if idx != -1:
                source_section = answer[idx:]
                break

        if not source_section:
            # No source section at all -- not a hallucination concern.
            return GuardrailResult(action=GuardrailAction.ALLOW)

        # Check whether any source mentioned in the answer is NOT in the
        # actual sources list.  We do a loose substring check.
        mismatched = []
        # Extract potential source references (e.g. document names / IDs).
        # Simple heuristic: look for quoted strings or bracketed references.
        cited_refs = re.findall(r"([《\[])(.*?)([》\]])", source_section)
        if not cited_refs:
            cited_refs = [
                ("", name, "") for name in re.findall(r"来源[：:]\s*(.+?)(?:\n|$)", source_section)
            ]

        for opening, cited, closing in cited_refs:
            if numbered_evidence and opening == "[" and closing == "]":
                index = re.fullmatch(r"证据([0-9]+)", cited)
                if index:
                    if not 1 <= int(index[1]) <= len(sources):
                        mismatched.append(cited)
                    continue
            cited_lower = cited.strip().lower()
            if not any(cited_lower in src.lower() or src.lower() in cited_lower for src in sources):
                mismatched.append(cited)

        if mismatched:
            log.warning("OutputGuardrail: mismatched source count={}", len(mismatched))
            return GuardrailResult(
                action=GuardrailAction.ESCALATE,
                reason="回答引用了不存在的来源",
                confidence=0.7,
                metadata={"mismatched_source_count": len(mismatched)},
            )

        return GuardrailResult(action=GuardrailAction.ALLOW)

    # ------------------------------------------------------------------
    # Orchestrator
    # ------------------------------------------------------------------

    def validate(
        self,
        answer: str,
        sources: list[str] | None = None,
        contexts: list[str] | None = None,
        cached_faith: float | None = None,
        grounding_assessment: dict | None = None,
        numbered_evidence: bool = False,
    ) -> GuardrailResult:
        """Run all output checks in sequence; return the most restrictive result."""
        # Priority order: BLOCK > ESCALATE > SANITIZE > ALLOW
        worst = GuardrailResult(action=GuardrailAction.ALLOW)

        # 1. Hallucination check (can produce ESCALATE)
        result = self._check_hallucination(
            answer,
            sources,
            contexts=contexts,
            cached_faith=cached_faith,
            grounding_assessment=grounding_assessment,
            numbered_evidence=numbered_evidence,
        )
        grounding_metadata = result.metadata.get("grounding")
        if result.sanitized_content is not None:
            answer = result.sanitized_content
        if result.action != GuardrailAction.ALLOW:
            worst = result

        # 2. Safety disclaimer (can produce SANITIZE)
        result = self._check_safety_disclaimer(answer)
        if result.action == GuardrailAction.SANITIZE:
            answer = result.sanitized_content or answer
            if worst.action == GuardrailAction.ALLOW:
                worst = result
            else:
                worst.sanitized_content = answer

        # 3. Structure check (can produce SANITIZE -- use potentially sanitized content)
        result = self._check_structure(answer)
        if result.action == GuardrailAction.SANITIZE and worst.action == GuardrailAction.ALLOW:
            worst = result

        # 升级审核的正文也需要脱敏。
        if self._config.enable_pii_check:
            from agent.guardrails.pii import detect_pii, redact_matches

            pii_matches = detect_pii(answer)
            if pii_matches:
                redacted = redact_matches(answer, pii_matches)
                log.info(
                    f"OutputGuardrail: redacting {len(pii_matches)} PII "
                    f"({', '.join(m.kind for m in pii_matches)})"
                )
                pii_meta = {"pii": [m.kind for m in pii_matches]}
                if worst.action == GuardrailAction.ESCALATE:
                    worst.sanitized_content = redacted
                    worst.metadata = {**worst.metadata, **pii_meta}
                else:
                    worst = GuardrailResult(
                        action=GuardrailAction.SANITIZE,
                        reason=f"redacted {len(pii_matches)} PII occurrence(s)",
                        sanitized_content=redacted,
                        confidence=1.0,
                        metadata={**worst.metadata, **pii_meta},
                    )

        if grounding_metadata is not None:
            worst.metadata["grounding"] = grounding_metadata
        if worst.action != GuardrailAction.ALLOW:
            log.info(f"OutputGuardrail: {worst.action.value} - {worst.reason}")

        return worst
