"""Select the measured personal RAG pipeline or the individually configured policies."""

from __future__ import annotations

import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path

# 已通过同机完整问答验收的算法组合。未选用的实验也显式固定，便于重放。
PERSONAL_OPTIONS = {
    "RAG_QUERY_PLANNING_ENABLED": False,
    "RAG_DIRECT_RETRIEVAL_ENABLED": True,
    "RETRIEVAL_TYPED_COMPARISON_ENABLED": True,
    "RETRIEVAL_SUPPORTED_COMPARISON_SELECTION_ENABLED": True,
    "GRADE_SUPPORTED_COMPARISON_ENABLED": True,
    "CONTROL_LLM_NO_THINK_ENABLED": True,
    "FAST_LLM_NO_THINK_ENABLED": True,
    "FAST_CITATION_PROMPT_ENABLED": True,
    "FAST_ANSWER_CONTRACT_ENABLED": False,
    "FAST_QUERY_REREAD_ENABLED": True,
    "FAST_EVIDENCE_LED_ANSWER_ENABLED": True,
    "FAST_COMPACT_EVIDENCE_ENABLED": False,
    "FAST_NUMERIC_COMPARISON_ENABLED": False,
    "FAST_COMPARISON_PLAN_ENABLED": True,
    "DEEP_EVIDENCE_LED_GENERATION_ENABLED": True,
    "DEEP_COMPARISON_PLAN_ENABLED": True,
    "GROUNDING_SOURCE_CONTEXT_ENABLED": True,
    "GROUNDING_SOURCE_MAPPING_ENABLED": True,
    "GROUNDING_STRUCTURAL_HEADINGS_ENABLED": True,
    "JUDGE_LLM_NO_THINK_ENABLED": True,
    "JUDGE_TOKEN_LIMIT_COMPAT_ENABLED": True,
    "JUDGE_SINGLE_CONTRACT_ENABLED": True,
    "JUDGE_BATCH_CONTRACT_ENABLED": False,
    "OLLAMA_TOKEN_LIMIT_COMPAT_ENABLED": False,
    "PERSONAL_RAG_CONTROL_ENABLED": True,
    "PERSONAL_RAG_ADAPTIVE_SYNTHESIS_ENABLED": True,
    "PERSONAL_RAG_VERIFICATION_ENABLED": True,
}


@lru_cache(maxsize=1)
def _bundled_profile():
    import yaml

    from core.prompts.domain_profile import DomainProfile

    # 兼容直接修改随仓库 general.yaml 的既有部署。只在进程首次选路时读取。
    path = Path(__file__).resolve().parents[1] / "data/profiles/general.yaml"
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        normalized = json.dumps(data, sort_keys=True, ensure_ascii=False).encode()
        if (
            hashlib.sha256(normalized).hexdigest()
            == "7e1403b8944bfb4512ae611188f4f60b3d3471035b80e2c6d77d5f2e9c57110d"
        ):
            return DomainProfile.from_dict(data)
    except (OSError, ValueError, TypeError, yaml.YAMLError):
        pass
    return None


_DEFAULT = object()


def _supports_personal(settings, endpoint, model) -> bool:
    """Check this installation and the model actually selected for the operation."""
    from core.prompts.domain_profile import get_active_profile
    from models.inference_engine import local_inference_engine

    return (
        (os.getenv("DOMAIN_PROFILE") or "general").strip() == "general"
        and (settings.LLM_MODEL if model is _DEFAULT else model) == "qwen3.5:9b"
        and local_inference_engine(settings.OPENAI_BASE_URL if endpoint is _DEFAULT else endpoint)
        == "ollama"
        and settings._EMBEDDING_SETTINGS.is_bge_m3
        and get_active_profile() == _bundled_profile()
    )


def model_identity(source) -> dict:
    """Identify an injected client; a lazy unbound caller uses the deployment defaults."""
    if source is None:
        return {}
    return {
        "endpoint": getattr(source, "openai_api_base", None),
        "model": getattr(source, "model_name", None),
    }


def enabled(name: str, *, endpoint=_DEFAULT, model=_DEFAULT, flexible: bool = False) -> bool:
    """Read one option, preserving explicit per-option values on existing installations."""
    from utils import env_utils

    # 直接使用技能或 CLI 时也先加载该部署的 .env。
    raw = os.getenv(name)
    mode = os.getenv("RAG_ARCHITECTURE", "").strip().lower()
    if (
        name in PERSONAL_OPTIONS
        and (mode == "personal" or (not mode and raw is None))
        and _supports_personal(env_utils, endpoint, model)
    ):
        return PERSONAL_OPTIONS[name]
    if flexible:
        return (raw or "").strip().lower() in {"true", "yes", "on", "1"}
    return (raw or "").lower() == "true"
