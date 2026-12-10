"""Record skill metrics without retaining the completed requests that produced them."""

from __future__ import annotations

from agent.metrics.types import CostRecord, QualitySignal, TokenUsage
from utils.log_utils import log

__all__ = ["MetricsCollector", "get_metrics_collector"]


class MetricsCollector:
    """Keep scalar totals and publish per-call values to the log."""

    def __init__(self) -> None:
        self._run_tokens: int = 0
        self._run_cost: float = 0.0
        self._run_skill_durations: dict[str, float] = {}

    # ------------------------------------------------------------------
    # Recording (used by agent/metrics/integration.py)
    # ------------------------------------------------------------------

    def record_token_usage(self, skill_name: str, usage: TokenUsage) -> None:
        """Record token usage for a skill. Accumulates into run totals."""
        self._run_tokens += usage.total_tokens
        log.debug(
            f"Metrics: {skill_name} used {usage.total_tokens} tokens "
            f"(prompt={usage.prompt_tokens}, completion={usage.completion_tokens})"
        )

    def record_cost(self, record: CostRecord) -> None:
        """Accumulate cost and publish the completed record."""
        self._run_cost += record.estimated_cost_usd
        log.debug(f"Metrics: {record.skill_name} cost ${record.estimated_cost_usd:.6f}")

    def record_quality(self, signal: QualitySignal) -> None:
        """Publish a completed quality signal."""
        log.debug(
            f"Metrics: {signal.skill_name} quality signal {signal.signal_type}={signal.value}"
        )

    def record_duration(self, skill_name: str, duration_ms: float) -> None:
        """Store per-skill execution timing for the current run."""
        self._run_skill_durations[skill_name] = duration_ms
        log.debug(f"Metrics: {skill_name} took {duration_ms:.1f}ms")


# ----------------------------------------------------------------------
# Module-level singleton
# ----------------------------------------------------------------------

_collector: MetricsCollector | None = None


def get_metrics_collector() -> MetricsCollector:
    """Get or create the global MetricsCollector singleton."""
    global _collector
    if _collector is None:
        _collector = MetricsCollector()
    return _collector
