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
        """Validate an agent response.  Returns the check result.

        ``cached_faith`` is an optional grounding-faithfulness fraction that
        was already computed upstream (by the generate skill). When provided it
        short-circuits the semantic grounding check so the judge is not invoked
        a second time on the hot path.
        """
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
        result.messages[-1].content = SAFE_OUTPUT_MESSAGE
        result.messages[-1].additional_kwargs["confidence"] = None
        receipt = {"action": "sanitize", "degraded": True, "grounding": None}
        result.state_updates.setdefault("shared_state", {})["answer_validation"] = receipt
        result.metadata.update(answer_validation=receipt, output_check_failed=True)

    def create_before_hook(self) -> Callable:
        """
        Return a ``before`` hook compatible with the harness lifecycle.

        Signature: ``(skill_name: str, context: SkillContext) -> None``

        Raises ``GuardrailBlockError`` when the input is blocked.
        """

        def _before_hook(skill_name: str, context) -> None:  # type: ignore[annots]
            # Extract last human message
            last_human = None
            for msg in reversed(context.messages):
                if hasattr(msg, "type") and msg.type == "human":
                    last_human = msg
                    break
                # LangChain HumanMessage
                if msg.__class__.__name__ == "HumanMessage":
                    last_human = msg
                    break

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

        return _before_hook

    def create_after_hook(self) -> Callable:
        """
        Return an ``after`` hook compatible with the harness lifecycle.

        Signature: ``(skill_name: str, context, result: SkillResult) -> None``

        Only activates when ``skill_name == "generate"``.
        - SANITIZE: modifies ``result.messages[-1].content`` in-place.
        - ESCALATE: attaches metadata to ``result``.
        """

        def _after_hook(skill_name: str, context, result) -> None:  # type: ignore[annots]
            if skill_name != "generate":
                return

            if not result or not result.messages or not result.messages[-1].content:
                return

            last_msg = result.messages[-1]
            content = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

            # Gather sources (names) and contexts (actual chunk text) from
            # shared_state. contexts enable the semantic grounding check.
            sources: list[str] | None = None
            contexts: list[str] | None = None
            shared = {
                **getattr(context, "shared_state", {}),
                **result.state_updates.get("shared_state", {}),
            }
            sources = shared.get("sources")
            contexts = shared.get("retrieved_contexts")
            # The generate skill already computed grounding faithfulness via the
            # same judge; reuse it to avoid a duplicate per-claim judge round
            # trip on the hot path.
            cached_faith = None
            assessment = None
            cached_faith = shared.get("grounding_faithfulness")
            assessment = shared.get("grounding_assessment")

            guard_result = self.finalize_output(
                content,
                sources=sources,
                contexts=contexts,
                cached_faith=cached_faith,
                grounding_assessment=assessment,
            )
            if hasattr(result, "metadata") and "grounding" in guard_result.metadata:
                result.metadata["grounding"] = guard_result.metadata["grounding"]
            receipt = guard_result.metadata["answer_validation"]
            result.state_updates.setdefault("shared_state", {})["answer_validation"] = receipt
            result.metadata["answer_validation"] = receipt
            if guard_result.metadata.get("output_check_failed"):
                self.fail_closed(result)
                return

            if guard_result.action == GuardrailAction.SANITIZE:
                if guard_result.sanitized_content is not None:
                    log.info("GuardrailManager: sanitizing output")
                    last_msg.content = guard_result.sanitized_content
                # Persist grounding metadata onto the result for confidence calc.
                if hasattr(result, "metadata") and "grounding" in guard_result.metadata:
                    result.metadata["grounding"] = guard_result.metadata["grounding"]

            elif guard_result.action == GuardrailAction.ESCALATE:
                log.warning("GuardrailManager: escalating output")
                # If the verdict also carries redacted content (e.g. an ESCALATE
                # hallucination that contained PII), apply the redaction to the
                # served message so raw PII is never delivered on the escalation
                # path either. Composes with ESCALATE rather than replacing it.
                if guard_result.sanitized_content is not None and hasattr(last_msg, "content"):
                    last_msg.content = guard_result.sanitized_content
                if hasattr(result, "metadata"):
                    result.metadata["hallucination_flag"] = True
                    result.metadata["guardrail_escalation"] = {
                        "reason": "output_requires_review",
                        "confidence": guard_result.confidence,
                        **guard_result.metadata,
                    }

        return _after_hook
