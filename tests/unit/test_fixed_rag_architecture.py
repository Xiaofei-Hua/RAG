"""Exercise default architecture selection at application and model-call boundaries."""

from dataclasses import replace

import pytest


@pytest.fixture
def local_stack(monkeypatch):
    from core.prompts.domain_profile import reset_active_profile
    from utils import env_utils

    monkeypatch.setattr(env_utils, "LLM_MODEL", "qwen3.5:9b")
    monkeypatch.setattr(env_utils, "OPENAI_BASE_URL", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(
        env_utils,
        "_EMBEDDING_SETTINGS",
        replace(env_utils._EMBEDDING_SETTINGS, is_bge_m3=True, provider="local"),
    )
    monkeypatch.setenv("DOMAIN_PROFILE", "general")
    for key in ("RAG_ARCHITECTURE", "RAG_DIRECT_RETRIEVAL_ENABLED", "JUDGE_LLM_NO_THINK_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    reset_active_profile()
    yield
    reset_active_profile()


def test_default_pin_and_configured_factors(local_stack, monkeypatch):
    from core.rag_architecture import enabled

    flag = "RAG_DIRECT_RETRIEVAL_ENABLED"
    assert enabled(flag)
    monkeypatch.setenv(flag, "false")
    assert not enabled(flag)
    monkeypatch.setenv("RAG_ARCHITECTURE", "personal")
    assert enabled(flag)
    monkeypatch.setenv("FAST_COMPACT_EVIDENCE_ENABLED", "true")
    assert not enabled("FAST_COMPACT_EVIDENCE_ENABLED")
    monkeypatch.setenv("RAG_ARCHITECTURE", "configured")
    assert not enabled(flag) and enabled("FAST_COMPACT_EVIDENCE_ENABLED")
    assert not enabled("JUDGE_LLM_NO_THINK_ENABLED")


def test_only_matching_deployments_and_model_calls_inherit_defaults(local_stack, monkeypatch):
    from core.rag_architecture import enabled
    from utils import env_utils

    flag = "JUDGE_LLM_NO_THINK_ENABLED"
    monkeypatch.setenv("RAG_ARCHITECTURE", "personal")
    assert enabled(flag)
    assert not enabled(flag, endpoint="https://example.com/v1")
    assert not enabled(flag, model="other:9b")
    assert not enabled(flag, model=None)
    assert not enabled(flag, endpoint=None)
    monkeypatch.setenv("DOMAIN_PROFILE", "aviation_phm")
    assert not enabled(flag)
    monkeypatch.setenv("DOMAIN_PROFILE", "general")
    monkeypatch.setattr(
        env_utils,
        "_EMBEDDING_SETTINGS",
        replace(env_utils._EMBEDDING_SETTINGS, is_bge_m3=False, provider="api"),
    )
    assert not enabled(flag)


def test_custom_general_profile_preserves_existing_controls(local_stack, monkeypatch):
    from core.prompts import domain_profile
    from core.rag_architecture import enabled

    profile = domain_profile.get_active_profile()
    custom = replace(profile, refusal_message="按本地领域说明处理缺项。")
    monkeypatch.setattr(domain_profile, "get_active_profile", lambda: custom)
    assert not enabled("RAG_DIRECT_RETRIEVAL_ENABLED")
    monkeypatch.setenv("RAG_DIRECT_RETRIEVAL_ENABLED", "true")
    assert enabled("RAG_DIRECT_RETRIEVAL_ENABLED")


def test_fast_chain_is_bound_to_the_selected_client(local_stack, monkeypatch):
    from langchain_openai import ChatOpenAI

    from core.fast_mode import _get_chain

    monkeypatch.setattr("core.fast_mode._chain", None)

    local = ChatOpenAI(model="qwen3.5:9b", base_url="http://127.0.0.1:11434/v1", api_key="test")
    other = ChatOpenAI(
        model="another-model", base_url="https://different.invalid/v1", api_key="test"
    )
    first = _get_chain(local)
    assert _get_chain(local) is first
    second = _get_chain(other)
    assert second is not first
    assert _get_chain(other) is second
    assert _get_chain(local) is not second
