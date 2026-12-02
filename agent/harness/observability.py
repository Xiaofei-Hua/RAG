"""Collect skill timings, failures and metadata for a harness run."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from utils.log_utils import log

__all__ = [
    "SkillTrace",
    "TraceCollector",
]


@dataclass
class SkillTrace:
    """Timing and outcome of one skill execution."""

    skill_name: str
    start_time: float
    end_time: float = 0.0
    duration_ms: float = 0.0
    status: str = ""
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def finish(
        self,
        status: str,
        error: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Finalize the trace with timing and status."""
        self.end_time = time.perf_counter()
        self.duration_ms = (self.end_time - self.start_time) * 1000
        self.status = status
        self.error = error
        if metadata:
            self.metadata.update(metadata)

    def to_dict(self) -> dict[str, Any]:
        """Convert to a plain dict for serialization."""
        return {
            "skill_name": self.skill_name,
            "duration_ms": round(self.duration_ms, 2),
            "status": self.status,
            "error": self.error,
            "metadata": self.metadata,
        }


class TraceCollector:
    """Own the ordered traces and elapsed time of one run."""

    def __init__(self):
        self._traces: list[SkillTrace] = []
        self._run_start: float = 0.0
        self._run_end: float = 0.0

    def begin_run(self) -> None:
        """Mark the start of an agent run."""
        self._traces.clear()
        self._run_start = time.perf_counter()
        self._run_end = 0.0

    def end_run(self) -> None:
        """Mark the end of an agent run."""
        self._run_end = time.perf_counter()

    def begin(self, skill_name: str) -> SkillTrace:
        """Start a skill trace and retain its position in execution order."""
        trace = SkillTrace(
            skill_name=skill_name,
            start_time=time.perf_counter(),
        )
        self._traces.append(trace)
        return trace

    @property
    def traces(self) -> list[SkillTrace]:
        """Get all recorded traces."""
        return list(self._traces)

    @property
    def total_duration_ms(self) -> float:
        """Total run duration in milliseconds."""
        if self._run_end > 0:
            return (self._run_end - self._run_start) * 1000
        return 0.0

    def summary(self) -> dict[str, Any]:
        """Serialize the run with separate skill and failure records."""
        skill_summaries, errors = [], []
        for trace in self._traces:
            record = trace.to_dict()
            skill_summaries.append(record)
            if trace.status == "failure":
                errors.append(record.copy())

        return {
            "total_duration_ms": round(self.total_duration_ms, 2),
            "skill_count": len(self._traces),
            "skills": skill_summaries,
            "errors": errors,
            "success": len(errors) == 0,
        }

    def get_skill_trace(self, skill_name: str) -> SkillTrace | None:
        """Get the last trace for a given skill name."""
        for trace in reversed(self._traces):
            if trace.skill_name == skill_name:
                return trace
        return None

    def log_summary(self) -> None:
        """Log a summary of the run."""
        s = self.summary()
        log.info(
            f"Trace summary: {s['skill_count']} skills, "
            f"{s['total_duration_ms']:.0f}ms total, "
            f"success={s['success']}"
        )
        for skill in s["skills"]:
            log.debug(
                f"  {skill['skill_name']}: {skill['duration_ms']:.0f}ms, status={skill['status']}"
            )


_global_collector: TraceCollector | None = None


def get_trace_collector() -> TraceCollector:
    """Get or create the global trace collector."""
    global _global_collector
    if _global_collector is None:
        _global_collector = TraceCollector()
    return _global_collector
