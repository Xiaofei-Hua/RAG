"""Public evaluation API. Load scoring, persistence and feedback only when used."""

from importlib import import_module

_EXPORTS = {
    name: module
    for module, names in (
        (
            "types",
            (
                "EvalCase",
                "EvalScore",
                "EvalResult",
                "EvalReport",
                "EvalRunSummary",
                "MetricDelta",
                "RegressionReport",
            ),
        ),
        ("runner", ("EvalRunner",)),
        ("scorer", ("EvalScorer",)),
        ("judge", ("LLMJudge", "TrustworthyMetrics", "get_judge")),
        ("dataset", ("load_dataset", "append_cases")),
        (
            "history",
            ("save_run", "load_history", "latest_summary", "compare_runs", "DEFAULT_THRESHOLDS"),
        ),
        ("inference_store", ("InferenceRecord", "InferenceStore", "get_inference_store")),
        ("sampler", ("should_sample",)),
        (
            "candidates",
            (
                "CandidateRecord",
                "promote_to_candidate",
                "list_candidates",
                "promote_candidate_to_golden",
            ),
        ),
        ("flywheel", ("on_negative_feedback", "get_retrieval_misses")),
    )
    for name in names
}
__all__ = list(_EXPORTS)


def __getattr__(name):
    if name not in _EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{_EXPORTS[name]}", __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(__all__))
