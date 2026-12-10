from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest


def payload(**overrides):
    return {
        "question": "设备 A12 的维护间隔是多少？",
        "match_question": "设备 A12 的维护间隔是多少？",
        "corrected_answer": "维护间隔为 60 天。",
        "session_id": "session-1",
        "message_id": "message-1",
        **overrides,
    }


def test_pending_publish_revision_and_restart(tmp_path):
    from agent.feedback.corrections import CorrectionConflict, CorrectionStore

    path = str(tmp_path / "corrections.db")
    store = CorrectionStore(path)
    try:
        pending = store.create(payload(), profile="general")
        assert pending["status"] == "pending"
        assert store.candidates("general", "none", "") == []
        assert store.create(payload(), profile="general")["id"] == pending["id"]
        active = store.update(pending["id"], 1, {"status": "active"}, profile="general")
        assert active["revision"] == 2
        with pytest.raises(CorrectionConflict):
            store.update(active["id"], 1, {"status": "disabled"}, profile="general")
        assert len(store.history(active["id"], profile="general")) == 2
    finally:
        store.close()
    reopened = CorrectionStore(path)
    try:
        assert reopened.candidates("general", "none", "")[0]["id"] == active["id"]
        assert reopened.candidates("other", "none", "") == []
        assert reopened.candidates("general", 'sources:["private"]', "") == []
    finally:
        reopened.close()


def test_concurrent_duplicate_publish_and_atomic_supersession(tmp_path):
    from agent.feedback.corrections import CorrectionStore

    stores = [CorrectionStore(str(tmp_path / "c.db")) for _ in range(2)]
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            rows = list(
                executor.map(lambda s: s.create(payload(), profile="general", active=True), stores)
            )
        assert rows[0]["id"] == rows[1]["id"]
        newer = stores[0].create(
            payload(corrected_answer="维护间隔为 90 天。"), profile="general", active=True
        )
        assert [r["id"] for r in stores[1].candidates("general", "none", "")] == [newer["id"]]
        assert stores[0].history(rows[0]["id"], profile="general")[-1]["status"] == "disabled"
    finally:
        for store in stores:
            store.close()


def test_publish_namespace_does_not_replay_pending(tmp_path):
    from agent.feedback.corrections import CorrectionStore

    store = CorrectionStore(str(tmp_path / "c.db"))
    try:
        pending = store.create(payload(), profile="general")
        active = store.create(payload(), profile="general", active=True)
        assert active["status"] == "active"
        assert active["id"] != pending["id"]
        store.update(active["id"], 1, {"status": "disabled"}, profile="general")
        assert store.create(payload(), profile="general", active=True)["status"] == "disabled"
    finally:
        store.close()


@pytest.mark.parametrize(
    "left,right", [("A+B？", "AB？"), ("x<=5", "x>=5"), ("版本1.2", "版本12"), ("5!", "5")]
)
def test_exact_normalization_preserves_semantics(left, right):
    from agent.feedback.corrections import normalize_question

    assert normalize_question(left) != normalize_question(right)


def test_exact_not_starved_by_newer_inapplicable_versions(tmp_path):
    from agent.feedback.corrections import CorrectionStore, select_corrections

    store = CorrectionStore(str(tmp_path / "c.db"))
    try:
        expected = store.create(payload(), profile="general", active=True)
        for index in range(504):
            store.create(payload(version=f"v{index}"), profile="general", active=True)
        assert (
            select_corrections(store, payload()["question"], "general")[0]["id"] == expected["id"]
        )
    finally:
        store.close()


@pytest.mark.parametrize(
    "question,version", [("settings v1", "v1"), ("settings 2024 Q4", "2024 Q4")]
)
def test_english_and_multiword_version_boundaries(tmp_path, question, version):
    from agent.feedback.corrections import CorrectionStore, select_corrections

    store = CorrectionStore(str(tmp_path / "c.db"))
    try:
        row = store.create(
            payload(question=question, match_question=question, version=version),
            profile="general",
            active=True,
        )
        assert select_corrections(store, question, "general")[0]["id"] == row["id"]
    finally:
        store.close()


def test_specific_version_wins_over_newer_generic_exact(tmp_path):
    from agent.feedback.corrections import CorrectionStore, select_corrections

    store = CorrectionStore(str(tmp_path / "c.db"))
    try:
        specific = store.create(
            payload(question="settings v1", match_question="settings v1", version="v1"),
            profile="general",
            active=True,
        )
        store.create(
            payload(
                question="settings v1",
                match_question="settings v1",
                version="",
                corrected_answer="通用答案",
            ),
            profile="general",
            active=True,
        )
        selected = select_corrections(store, "settings v1", "general")
        assert [row["id"] for row in selected] == [specific["id"]]
    finally:
        store.close()


def test_matching_scope_version_and_pii(tmp_path):
    from agent.feedback.corrections import CorrectionStore, select_corrections

    store = CorrectionStore(str(tmp_path / "c.db"))
    try:
        store.create(payload(), profile="general", active=True)
        assert (
            select_corrections(store, "设备A12的维护间隔是多少?", "general")[0]["match_type"]
            == "exact"
        )
        assert not select_corrections(store, "设备A13的维护间隔是多少?", "general")
        assert not select_corrections(store, payload()["question"], "other")
        store.create(
            payload(question="v1 的设置？", match_question="v1 的设置？", version="v1"),
            profile="general",
            active=True,
        )
        assert not select_corrections(store, "v10 的设置？", "general")
        store.create(
            payload(question="联系 user@example.com", match_question="联系 user@example.com"),
            profile="general",
            active=True,
        )
        assert not select_corrections(store, "联系 other@example.com", "general")
    finally:
        store.close()


def test_exact_correction_does_not_scan_similar_candidates(tmp_path):
    from agent.feedback.corrections import CorrectionStore, select_corrections

    store = CorrectionStore(str(tmp_path / "matching.db"))
    try:
        exact = store.create(payload(), profile="general", active=True)
        store.create(
            payload(question="另一个问题", match_question="另一个问题"),
            profile="general",
            active=True,
        )
        queries = []
        store._conn.set_trace_callback(queries.append)
        selected = select_corrections(store, payload()["question"], "general")
        assert [row["id"] for row in selected] == [exact["id"]]
        assert len([sql for sql in queries if sql.lstrip().upper().startswith("SELECT")]) == 1
    finally:
        store.close()
