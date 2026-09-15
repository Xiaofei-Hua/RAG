#!/usr/bin/env python3
"""
F-05 — prompt signature must cover the intent prompt.

Bug2 Layer ③ changes prompts['intent'], but api/main.py:84 and the
/api/prompt-status endpoint (chat.py:492) only hashed GENERATE_SYSTEM_PROMPT.
Changing the intent prompt left the signature unchanged, so ops/audit could
not detect intent-prompt drift (REQ-RG-016 ineffective).

The fix extends the signature to aggregate the generate + intent prompts.

Run: uv run --frozen python -m pytest tests/unit/test_prompt_signature.py -v
"""

from __future__ import annotations

import hashlib
import sys
from unittest.mock import Mock

import pytest

sys.path.insert(0, ".")


@pytest.fixture(autouse=True)
def _reset_profile():
    from core.prompts.domain_profile import reset_active_profile

    reset_active_profile()
    yield
    reset_active_profile()


class TestPromptSignatureCoversIntent:
    """[REQ-RG-016/F-05] The signature MUST change when the intent prompt changes."""

    def test_signature_aggregates_intent_prompt(self):
        """The prompt-status signature must hash both generate and intent
        prompts, so changing either is detectable."""
        from core.prompts.profile_prompts import (
            GENERATE_SYSTEM_PROMPT,
            GRADE_HUMAN_PROMPT,
            GRADE_SYSTEM_PROMPT,
            INTENT_CLASSIFICATION_PROMPT,
            PER_DOC_GRADE_HUMAN_PROMPT,
            PER_DOC_GRADE_SYSTEM_PROMPT,
        )

        client = pytest.importorskip("fastapi.testclient").TestClient
        # Reuse the in-process app (the conftest client fixture disables the
        # reranker but the prompt-status endpoint is independent of retrieval).
        from api.main import app

        with client(app) as c:
            resp = c.get("/api/chat/prompt-status")
            assert resp.status_code == 200
            actual_sig = resp.json()["generate_prompt_signature"]

        # The expected signature aggregates generate + intent prompts.
        expected = hashlib.sha1(
            (
                GENERATE_SYSTEM_PROMPT
                + INTENT_CLASSIFICATION_PROMPT
                + PER_DOC_GRADE_SYSTEM_PROMPT
                + PER_DOC_GRADE_HUMAN_PROMPT
                + GRADE_SYSTEM_PROMPT
                + GRADE_HUMAN_PROMPT
            ).encode("utf-8")
        ).hexdigest()[:12]
        assert actual_sig == expected, (
            "signature must aggregate generate + intent prompts (F-05); "
            f"got {actual_sig}, expected {expected}"
        )

    @pytest.mark.parametrize(
        "field",
        [
            "GENERATE_SYSTEM_PROMPT",
            "INTENT_CLASSIFICATION_PROMPT",
            "PER_DOC_GRADE_SYSTEM_PROMPT",
            "PER_DOC_GRADE_HUMAN_PROMPT",
            "GRADE_SYSTEM_PROMPT",
            "GRADE_HUMAN_PROMPT",
        ],
    )
    def test_prompt_change_detected_by_signature(self, monkeypatch, field):
        """If the intent prompt text changes, the signature must change."""
        import api.routers.chat as chat_mod

        original = getattr(chat_mod, field, "")
        client = pytest.importorskip("fastapi.testclient").TestClient
        from api.main import app

        with client(app) as c:
            base_sig = c.get("/api/chat/prompt-status").json()["generate_prompt_signature"]

        # Mutate the intent prompt as seen by the endpoint (chat.py binds the
        # constant at import, so patch chat_mod's binding, not profile_prompts).
        monkeypatch.setattr(
            chat_mod,
            field,
            original + "\n# additional rule",
            raising=False,
        )
        with client(app) as c:
            mutated_sig = c.get("/api/chat/prompt-status").json()["generate_prompt_signature"]

        assert base_sig != mutated_sig, "intent prompt change must alter the signature (F-05)"

    @pytest.mark.parametrize("field", ["GRADE_SYSTEM_PROMPT", "GRADE_HUMAN_PROMPT"])
    def test_startup_and_endpoint_observe_grade_changes(self, monkeypatch, field):
        from fastapi.testclient import TestClient

        import api.main as main
        import api.routers.chat as chat

        with TestClient(main.app) as client:
            before = client.get("/api/chat/prompt-status").json()["generate_prompt_signature"]
        info = Mock()
        monkeypatch.setattr(main.log, "info", info)
        for module in (main, chat):
            monkeypatch.setattr(module, field, getattr(module, field) + "\n新增规则")
        with TestClient(main.app) as client:
            after = client.get("/api/chat/prompt-status").json()["generate_prompt_signature"]
        assert after != before
        profile_logs = [
            str(call.args[0])
            for call in info.call_args_list
            if call.args and str(call.args[0]).startswith("Domain Profile:")
        ]
        assert len(profile_logs) == 1
        assert f"sig={after}" in profile_logs[0]
