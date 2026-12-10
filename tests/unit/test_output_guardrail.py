#!/usr/bin/env python3
"""
F10 — PII SANITIZE composes with ESCALATE (does not pre-empt it).

A hallucinated answer that also contains PII must STAY ESCALATE *and* be
redacted — the previous early-``return`` discarded the ESCALATE verdict and
delivered a "clean" sanitized answer. This test asserts the full path:
  - producer (OutputGuardrail.validate) keeps ESCALATE + attaches sanitized_content
  - consumer (GuardrailManager after-hook) applies sanitized_content to the
    served message, so raw PII never reaches the user even on escalation.

Run: pytest tests/unit/test_output_guardrail.py -v
"""

from __future__ import annotations

import sys

import pytest

sys.path.insert(0, ".")


class TestPIIComposesWithEscalate:
    def test_producer_keeps_escalate_and_attaches_redacted_content(self, monkeypatch):
        from agent.guardrails.grounding_guardrail import GroundingResult
        from agent.guardrails.output_guardrails import OutputGuardrail
        from agent.guardrails.prompts import INJECTION_PATTERNS  # noqa: F401
        from agent.guardrails.types import GuardrailAction, GuardrailConfig

        cfg = GuardrailConfig(enable_grounding_check=True, grounding_escalate_threshold=0.0)
        og = OutputGuardrail(cfg)
        monkeypatch.setattr(
            "agent.guardrails.grounding_guardrail.check_grounding",
            lambda *args: GroundingResult(faithfulness=0.0, supported=0, total=1),
        )
        answer = "联系工程师，电话 13812345678。"
        result = og.validate(answer, sources=["manual"], contexts=["无关上下文"])
        assert result.action == GuardrailAction.ESCALATE
        assert "13812345678" not in result.sanitized_content
        assert "已脱敏" in result.sanitized_content

    def test_consumer_applies_sanitization_on_escalate_path(self):
        """The manager's after-hook must redact the served message even when the
        verdict action is ESCALATE (the F10 consumer-side fix)."""
        from langchain_core.messages import AIMessage

        from agent.guardrails.manager import GuardrailManager
        from agent.guardrails.types import GuardrailAction, GuardrailResult
        from agent.skills.base import SkillResult, SkillStatus

        mgr = GuardrailManager()
        after = mgr.create_after_hook()

        # Build a SkillResult whose served message contains PII, then feed the
        # after-hook an ESCALATE verdict that ALSO carries sanitized_content
        # (exactly what the producer emits for an ESCALATE+PII answer).
        pii_answer = "工程师电话 13812345678，请回拨。"
        result = SkillResult(
            status=SkillStatus.SUCCESS,
            messages=[AIMessage(content=pii_answer)],
        )

        class _Ctx:
            shared_state = {}

        # Monkeypatch check_output to return ESCALATE + sanitized_content.
        redacted = pii_answer.replace("13812345678", "[已脱敏:phone]")
        mgr.check_output = lambda *a, **k: GuardrailResult(
            action=GuardrailAction.ESCALATE,
            reason="hallucination",
            sanitized_content=redacted,
            confidence=0.9,
            metadata={"pii": ["phone"]},
        )

        after("generate", _Ctx(), result)

        served = result.messages[-1].content
        # F10 AC: the SERVED message must be redacted, not the raw PII.
        assert "13812345678" not in served
        assert "已脱敏" in served
        # And the escalation metadata is still recorded.
        assert "guardrail_escalation" in result.metadata


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


def test_public_redaction_reuses_offsets_from_one_scan(monkeypatch):
    from agent.guardrails import pii
    from agent.guardrails.output_guardrails import OutputGuardrail
    from agent.guardrails.types import GuardrailConfig

    scan = pii.detect_pii
    scanned = []

    def record(text):
        scanned.append(text)
        return scan(text)

    monkeypatch.setattr(pii, "detect_pii", record)
    guard = OutputGuardrail(
        GuardrailConfig(enable_safety_check=False, enable_structure_check=False)
    )
    text = "联系人 alice@example.test，备用地址 bob@example.test。"
    result = guard.validate(text)
    assert result.sanitized_content == "联系人 [已脱敏:email]，备用地址 [已脱敏:email]。"
    assert result.metadata["pii"] == ["email", "email"]
    assert scanned == [text]
