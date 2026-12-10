from __future__ import annotations

import importlib

import pytest


@pytest.mark.parametrize(
    ("module_name", "class_name"),
    [
        ("agent.memory.store", "MemoryStore"),
        ("agent.feedback.escalation", "EscalationManager"),
    ],
)
@pytest.mark.parametrize("explicit", [False, True])
def test_store_resolves_current_default_without_overriding_explicit_path(
    module_name, class_name, explicit, tmp_path, monkeypatch
):
    module = importlib.import_module(module_name)
    caller = tmp_path / "caller"
    caller.mkdir()
    monkeypatch.chdir(caller)
    redirected = tmp_path / "redirected" / "store.db"
    selected = tmp_path / "explicit" / "store.db" if explicit else redirected
    monkeypatch.setattr(module, "DEFAULT_DB_PATH", str(redirected))

    store = (
        getattr(module, class_name)(str(selected)) if explicit else getattr(module, class_name)()
    )
    try:
        assert store._db_path == str(selected)
        assert selected.is_file()
        assert not (caller / "data").exists()
    finally:
        store.close()
