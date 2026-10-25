"""Independent policy factors for isolated real-model comparisons."""

FLAGS = {
    "query_planning": "RAG_QUERY_PLANNING_ENABLED",
    "control_no_think": "CONTROL_LLM_NO_THINK_ENABLED",
    "fast_no_think": "FAST_LLM_NO_THINK_ENABLED",
    "token_limit_compat": "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED",
}


def add_policy_options(parser):
    for name in FLAGS:
        parser.add_argument("--" + name.replace("_", "-"), action="store_true")


def policy_environment(args):
    return {key: str(bool(getattr(args, name, False))).lower() for name, key in FLAGS.items()}
