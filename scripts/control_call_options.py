"""Independent policy factors for isolated real-model comparisons."""

FLAGS = {
    "query_planning": "RAG_QUERY_PLANNING_ENABLED",
    "control_no_think": "CONTROL_LLM_NO_THINK_ENABLED",
    "fast_no_think": "FAST_LLM_NO_THINK_ENABLED",
    "deep_shared_generation": "DEEP_EVIDENCE_LED_GENERATION_ENABLED",
    "fast_citation_prompt": "FAST_CITATION_PROMPT_ENABLED",
    "typed_comparison": "RETRIEVAL_TYPED_COMPARISON_ENABLED",
    "supported_comparison_selection": "RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED",
    "supported_comparison_grade": "GRADE_SUPPORTED_COMPARISON_ENABLED",
    "deep_comparison_plan": "DEEP_COMPARISON_PLAN_ENABLED",
    "answer_contract": "FAST_ANSWER_CONTRACT_ENABLED",
    "query_reread": "FAST_QUERY_REREAD_ENABLED",
    "evidence_led_answer": "FAST_EVIDENCE_LED_ANSWER_ENABLED",
    "compact_evidence": "FAST_COMPACT_EVIDENCE_ENABLED",
    "numeric_comparison": "FAST_NUMERIC_COMPARISON_ENABLED",
    "comparison_plan": "FAST_COMPARISON_PLAN_ENABLED",
    "judge_no_think": "JUDGE_LLM_NO_THINK_ENABLED",
    "judge_token_limit_compat": "JUDGE_TOKEN_LIMIT_COMPAT_ENABLED",
    "grounding_source_context": "GROUNDING_SOURCE_CONTEXT_ENABLED",
    "grounding_source_mapping": "GROUNDING_SOURCE_MAPPING_ENABLED",
    "grounding_structural_headings": "GROUNDING_STRUCTURAL_HEADINGS_ENABLED",
    "judge_single_contract": "JUDGE_SINGLE_CONTRACT_ENABLED",
    "token_limit_compat": "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED",
}


def add_policy_options(parser):
    for name in FLAGS:
        parser.add_argument("--" + name.replace("_", "-"), action="store_true")


def policy_environment(args):
    if getattr(args, "application_defaults", False):
        return {}
    return {key: str(bool(getattr(args, name, False))).lower() for name, key in FLAGS.items()}


def observed_latency_summary(attempts):
    """Keep failures and missing checked bodies visible alongside successful latency."""
    from scripts.acceptance_support import percentile

    latencies = [latency for _, latency, _ in attempts]
    bodies = [body for _, _, body in attempts if body is not None]
    return {
        "attempts": len(attempts),
        "failed": sum(not ok for ok, _, _ in attempts),
        "latency_all_observed_ms": {
            "p50": percentile(latencies, 0.5),
            "p95": percentile(latencies, 0.95),
        },
        "checked_body_observed": len(bodies),
        "checked_body_missing": len(attempts) - len(bodies),
        "first_checked_body_ms": {"p50": percentile(bodies, 0.5), "p95": percentile(bodies, 0.95)},
    }
