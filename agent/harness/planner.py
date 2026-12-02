"""Plan the RAG skill path after the chat router has classified intent."""

from __future__ import annotations

from dataclasses import dataclass

from utils.log_utils import log

__all__ = [
    "ExecutionPlan",
    "PlanType",
    "Planner",
]


class PlanType:
    """Execution plan types."""

    THINKING = "thinking"
    FAST = "fast"
    DIRECT = "direct"  # General chat, no retrieval needed


@dataclass
class ExecutionPlan:
    """Ordered skill names and mode for one request."""

    plan_type: str
    skills: list[str]
    mode: str = ""

    # Pre-built plans for common paths
    @classmethod
    def thinking_plan(cls) -> ExecutionPlan:
        """Full thinking mode: agent -> retrieve -> grade -> generate/rewrite."""
        return cls(
            plan_type=PlanType.THINKING,
            skills=["agent", "retrieve", "grade", "generate", "rewrite"],
            mode="thinking",
        )

    @classmethod
    def fast_plan(cls) -> ExecutionPlan:
        """Fast mode: retrieve -> generate (no agent/grade/rewrite)."""
        return cls(plan_type=PlanType.FAST, skills=["retrieve", "generate"], mode="fast")

    @classmethod
    def direct_plan(cls) -> ExecutionPlan:
        """Direct response (no retrieval, just LLM)."""
        return cls(plan_type=PlanType.DIRECT, skills=["agent"], mode="direct")


class Planner:
    """Route explicit fast or direct requests, then apply the configured default."""

    def __init__(
        self,
        default_mode: str = "thinking",
        enable_fast_mode: bool = True,
    ):
        self._default_mode = default_mode
        self._enable_fast_mode = enable_fast_mode

    def plan(
        self,
        query: str = "",
        mode: str | None = None,
        **kwargs,
    ) -> ExecutionPlan:
        """Choose a path by mode. The query remains available to existing callers."""
        if mode == "direct":
            log.info("Planner: direct mode (explicit)")
            return ExecutionPlan.direct_plan()

        if self._enable_fast_mode and (mode == "fast" or self._default_mode == "fast"):
            source = "explicit" if mode == "fast" else "default"
            log.info("Planner: fast mode ({})", source)
            return ExecutionPlan.fast_plan()

        log.info("Planner: thinking mode (default)")
        return ExecutionPlan.thinking_plan()
