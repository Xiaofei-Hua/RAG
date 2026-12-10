from __future__ import annotations

from collections.abc import Callable

from agent.guardrails.input_guardrails import InputGuardrail
from agent.guardrails.output_guardrails import OutputGuardrail
from agent.guardrails.types import GuardrailAction, GuardrailConfig, GuardrailResult
from utils.log_utils import log

SAFE_OUTPUT_MESSAGE = "回答未能完成必要检查，请稍后重试或核对原始资料。"
REVIEW_NOTICE = "\n\n> 提示：本回答存在缺少依据支持的声明或引用，需要人工复核。"


class GuardrailBlockError(Exception):
    """Raised when an input guardrail blocks a message."""

    def __init__(self, message: str, *, degraded: bool = False):
        super().__init__(message)
        self.degraded = degraded


class GuardrailManager:
    """
    Central facade for the guardrail subsystem.

    Provides:
    - ``check_input`` / ``check_output`` for explicit guardrail calls.
    - ``create_before_hook`` / ``create_after_hook`` for integration with the
      agent harness lifecycle.
    """

    def __init__(self, config: GuardrailConfig | None = None):
        self._config = config or GuardrailConfig()
        self._input = InputGuardrail(self._config)
        self._output = OutputGuardrail(self._config)

    # ------------------------------------------------------------------
    # Direct API
    # ------------------------------------------------------------------

    def check_input(self, message: str) -> GuardrailResult:
        """Validate a user message.  Returns the check result."""
        return self._input.validate(message)

    def check_output(
        self,
        answer: str,
        sources: list[str] | None = None,
        contexts: list[str] | None = None,
        cached_faith: float | None = None,
        grounding_assessment: dict | None = None,
        numbered_evidence: bool = False,
    ) -> GuardrailResult:
        """Validate the answer, reusing any upstream grounding assessment."""
        options = {"contexts": contexts, "cached_faith": cached_faith}
        if grounding_assessment is not None:
            options["grounding_assessment"] = grounding_assessment
        if numbered_evidence:
            options["numbered_evidence"] = True
        return self._output.validate(answer, sources, **options)

    # ------------------------------------------------------------------
    # Harness hook factories
    # ------------------------------------------------------------------

    def finalize_output(self, answer: str, **options) -> GuardrailResult:
        """Apply checks once and return a public answer with a primitive receipt."""
        try:
            verdict = self.check_output(answer, **options)
        except Exception as exc:
            log.warning("Output check failed: {}", type(exc).__name__)
            verdict = self.unavailable_output()
        grounding = verdict.metadata.get("grounding")
        if isinstance(grounding, dict):
            fast_mode = grounding.get("reason") == "fast_mode"
            grounding = {
                key: value
                for key, value in grounding.items()
                if key
                in {
                    "raw_score",
                    "faithfulness",
                    "total",
                    "judged",
                    "unknown",
                    "coverage",
                    "degraded",
                    "cached",
                }
                and (value is None or isinstance(value, bool | int | float))
            }
            if fast_mode:
                grounding["reason"] = "fast_mode"
        else:
            grounding = None
        metadata = {
            key: value
            for key, value in verdict.metadata.items()
            if key in {"pii", "mismatched_source_count", "output_check_failed"}
        }
        if grounding is not None:
            metadata["grounding"] = grounding
        metadata["answer_validation"] = {
            "action": verdict.action.value,
            "degraded": bool(
                metadata.get("output_check_failed") or (grounding or {}).get("degraded")
            ),
            "grounding": grounding,
        }
        verdict.metadata = metadata
        verdict.sanitized_content = (
            verdict.sanitized_content if verdict.sanitized_content is not None else answer
        )
        if metadata.get("output_check_failed") or verdict.action in {
            GuardrailAction.BLOCK,
            GuardrailAction.ESCALATE,
        }:
            from models.local_rag_policy import bounded_local_rag

            if bounded_local_rag():
                verdict.sanitized_content = "本次回答未能完成输出检查，请重试。"
                verdict.metadata["output_check_failed"] = True
                verdict.metadata["answer_validation"]["degraded"] = True
                return verdict
        if verdict.action == GuardrailAction.ESCALATE:
            verdict.sanitized_content += REVIEW_NOTICE
        return verdict

    @staticmethod
    def unavailable_output() -> GuardrailResult:
        """Return a safe result even when constructing checks is unavailable."""
        return GuardrailResult(
            action=GuardrailAction.SANITIZE,
            sanitized_content=SAFE_OUTPUT_MESSAGE,
            metadata={
                "output_check_failed": True,
                "answer_validation": {"action": "sanitize", "degraded": True, "grounding": None},
            },
        )

    @staticmethod
    def fail_closed(result) -> None:
        """Replace unchecked content before any downstream hook can persist it."""
        safe = GuardrailManager.unavailable_output()
        result.messages[-1].content = safe.sanitized_content
        result.messages[-1].additional_kwargs["confidence"] = None
        result.state_updates.setdefault("shared_state", {})["answer_validation"] = safe.metadata[
            "answer_validation"
        ]
        result.metadata.update(safe.metadata)

    def create_before_hook(self) -> Callable:
        """Reject blocked input before the skill runs."""
        return self._before_hook

    def _before_hook(self, skill_name: str, context) -> None:
        last_human = next(
            (
                msg
                for msg in reversed(context.messages)
                if getattr(msg, "type", None) == "human" or msg.__class__.__name__ == "HumanMessage"
            ),
            None,
        )
        if last_human is None:
            return
        content = last_human.content if hasattr(last_human, "content") else str(last_human)
        try:
            result = self.check_input(content)
        except Exception as exc:
            log.warning("Input check failed: {}", type(exc).__name__)
            raise GuardrailBlockError("guardrail_unavailable", degraded=True) from None
        if result.action == GuardrailAction.BLOCK:
            log.warning(f"GuardrailManager: blocked input for skill '{skill_name}'")
            raise GuardrailBlockError(result.reason)

    def create_after_hook(self) -> Callable:
        """Apply the final public receipt before downstream hooks persist the answer."""
        return self._after_hook

    def _after_hook(self, skill_name: str, context, result) -> None:
        if (
            skill_name != "generate"
            or not result
            or not result.messages
            or not result.messages[-1].content
        ):
            return
        message = result.messages[-1]
        shared = {
            **getattr(context, "shared_state", {}),
            **result.state_updates.get("shared_state", {}),
        }
        verdict = self.finalize_output(
            message.content,
            sources=shared.get("sources"),
            contexts=shared.get("retrieved_contexts"),
            cached_faith=shared.get("grounding_faithfulness"),
            grounding_assessment=shared.get("grounding_assessment"),
        )
        if "grounding" in verdict.metadata:
            result.metadata["grounding"] = verdict.metadata["grounding"]
        receipt = verdict.metadata["answer_validation"]
        result.state_updates.setdefault("shared_state", {})["answer_validation"] = receipt
        result.metadata["answer_validation"] = receipt
        if verdict.metadata.get("output_check_failed"):
            self.fail_closed(result)
            if shared.get("generation_outcome"):
                from core.segmented_generation import generation_outcome

                message.content = verdict.sanitized_content
                result.state_updates["shared_state"]["generation_outcome"] = generation_outcome(
                    False, "output_check_failed"
                )
            return
        if verdict.action == GuardrailAction.SANITIZE:
            if verdict.sanitized_content is not None:
                log.info("GuardrailManager: sanitizing output")
                message.content = verdict.sanitized_content
        elif verdict.action == GuardrailAction.ESCALATE:
            log.warning("GuardrailManager: escalating output")
            if verdict.sanitized_content is not None:
                message.content = verdict.sanitized_content
            result.metadata["hallucination_flag"] = True
            result.metadata["guardrail_escalation"] = {
                "reason": "output_requires_review",
                "confidence": verdict.confidence,
                **verdict.metadata,
            }
