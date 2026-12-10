"""Legacy prompt constants derived from the active domain profile at import time."""

from __future__ import annotations

from core.prompts.domain_profile import get_active_profile

__all__ = [
    "GENERAL_CHAT_SYSTEM_PROMPT",
    "IDENTITY_RESPONSE",
    "GENERATE_SYSTEM_PROMPT",
    "GENERATE_HUMAN_PROMPT",
    "REWRITE_PROMPT",
    "GRADE_SYSTEM_PROMPT",
    "GRADE_HUMAN_PROMPT",
    "PER_DOC_GRADE_SYSTEM_PROMPT",
    "PER_DOC_GRADE_HUMAN_PROMPT",
    "INTENT_CLASSIFICATION_PROMPT",
    "AGENT_SYSTEM_PROMPT",
    "RETRIEVER_TOOL_NAME",
    "RETRIEVER_TOOL_DESCRIPTION",
    "DEGRADATION_HELP_TEXT",
]


# 工具名是领域无关的常量(不随 profile 变)。
RETRIEVER_TOOL_NAME = "rag_retriever"


# 兼容导出按导入时的领域求值；需要按请求读取的调用方直接取 active profile。
_profile = get_active_profile()

GENERAL_CHAT_SYSTEM_PROMPT = _profile.prompts["general_chat_system"]
IDENTITY_RESPONSE = _profile.identity_response
GENERATE_SYSTEM_PROMPT = _profile.prompts["generate_system"]
GENERATE_HUMAN_PROMPT = _profile.prompts["generate_human"]
REWRITE_PROMPT = _profile.prompts["rewrite"]
GRADE_SYSTEM_PROMPT = _profile.prompts["grade_system"]
GRADE_HUMAN_PROMPT = _profile.prompts["grade_human"]
PER_DOC_GRADE_SYSTEM_PROMPT = _profile.prompts["per_doc_grade_system"]
PER_DOC_GRADE_HUMAN_PROMPT = _profile.prompts["per_doc_grade_human"]
INTENT_CLASSIFICATION_PROMPT = _profile.prompts["intent"]
AGENT_SYSTEM_PROMPT = _profile.prompts["agent_system"]
RETRIEVER_TOOL_DESCRIPTION = _profile.retriever_tool_description
DEGRADATION_HELP_TEXT = _profile.degradation_help
