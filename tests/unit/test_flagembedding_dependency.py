from __future__ import annotations

from pathlib import Path

import pytest

PAYLOADS = (
    "FlagEmbedding/__init__.py",
    "FlagEmbedding/inference/embedder/encoder_only/m3.py",
)


def _lock(tmp_path: Path, version: str = "1.4.0") -> Path:
    path = tmp_path / "uv.lock"
    path.write_text(
        f'[[package]]\nname = "flagembedding"\nversion = "{version}"\n',
        encoding="utf-8",
    )
    return path


class _Distribution:
    def __init__(
        self,
        root: Path,
        *,
        version: str = "1.4.0",
        files: tuple[str, ...] | None = PAYLOADS,
        locate_error: Exception | None = None,
    ) -> None:
        self._root = root
        self._version = version
        self.files = files
        self._locate_error = locate_error

    @property
    def version(self) -> str:
        return self._version

    def locate_file(self, path: object) -> Path:
        if self._locate_error is not None:
            raise self._locate_error
        return self._root / str(path)


def _healthy_distribution(tmp_path: Path) -> _Distribution:
    for relative in PAYLOADS:
        payload = tmp_path / relative
        payload.parent.mkdir(parents=True, exist_ok=True)
        payload.write_text("# fixture\n", encoding="utf-8")
    return _Distribution(tmp_path)


def _healthy_status():
    from models.flagembedding_dependency import FlagEmbeddingStatus

    return FlagEmbeddingStatus(
        required=True,
        available=True,
        degraded=False,
        version="1.4.0",
        expected_version="1.4.0",
        reason=None,
        exception_type=None,
    )


def test_not_required_is_tri_state_and_does_not_touch_metadata(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    monkeypatch.setattr(
        dependency.metadata,
        "distribution",
        lambda _name: (_ for _ in ()).throw(AssertionError("metadata was inspected")),
    )

    status = dependency.inspect_flagembedding(required=False, lock_path=tmp_path / "missing")

    assert status.required is False
    assert status.available is None
    assert status.degraded is False
    assert status.reason == "not_required"


def test_probe_accepts_exact_locked_version_and_both_payloads(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    distribution = _healthy_distribution(tmp_path)
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: distribution)

    status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert status.available is True
    assert status.degraded is False
    assert status.version == status.expected_version == "1.4.0"
    assert status.reason is None


def test_probe_rejects_installed_version_drift(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    distribution = _healthy_distribution(tmp_path)
    distribution._version = "1.3.5"
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: distribution)

    status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert status.available is False
    assert status.degraded is True
    assert status.version == "1.3.5"
    assert status.expected_version == "1.4.0"
    assert status.reason == "version_mismatch"


def test_probe_maps_missing_distribution_to_stable_degraded_status(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    def missing(_name: str):
        raise dependency.metadata.PackageNotFoundError("secret-canary")

    monkeypatch.setattr(dependency.metadata, "distribution", missing)

    status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert status.available is False
    assert status.degraded is True
    assert status.reason == "missing_distribution"
    assert status.exception_type == "PackageNotFoundError"
    assert "secret-canary" not in repr(status)


def test_probe_maps_missing_file_record_to_stable_status(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    distribution = _Distribution(tmp_path, files=None)
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: distribution)

    status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert status.available is False
    assert status.degraded is True
    assert status.reason == "missing_file_record"


def test_probe_sanitizes_version_and_path_read_failures(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    class BrokenVersionDistribution(_Distribution):
        @property
        def version(self) -> str:
            raise UnicodeError("secret-canary-version")

    broken_version = BrokenVersionDistribution(tmp_path)
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: broken_version)
    version_status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert version_status.reason == "version_unreadable"
    assert version_status.exception_type == "UnicodeError"
    assert "secret-canary" not in repr(version_status)

    broken_path = _Distribution(tmp_path, locate_error=OSError("/secret/path-canary"))
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: broken_path)
    path_status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert path_status.reason == "payload_path_error"
    assert path_status.exception_type == "OSError"
    assert "path-canary" not in repr(path_status)


@pytest.mark.parametrize(
    ("missing", "reason"),
    (
        ("FlagEmbedding/__init__.py", "missing_init_payload"),
        ("FlagEmbedding/inference/embedder/encoder_only/m3.py", "missing_m3_payload"),
    ),
)
def test_probe_requires_recorded_payload_to_exist_on_disk(
    tmp_path, monkeypatch, missing, reason
) -> None:
    import models.flagembedding_dependency as dependency

    distribution = _healthy_distribution(tmp_path)
    (tmp_path / missing).unlink()
    monkeypatch.setattr(dependency.metadata, "distribution", lambda _name: distribution)

    status = dependency.inspect_flagembedding(lock_path=_lock(tmp_path))

    assert status.available is False
    assert status.degraded is True
    assert status.reason == reason


def test_probe_fails_closed_when_lock_entry_is_missing(tmp_path, monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    lock_path = tmp_path / "uv.lock"
    lock_path.write_text('[[package]]\nname = "other"\nversion = "1"\n', encoding="utf-8")
    monkeypatch.setattr(
        dependency.metadata, "distribution", lambda _name: _healthy_distribution(tmp_path)
    )

    status = dependency.inspect_flagembedding(lock_path=lock_path)

    assert status.available is False
    assert status.degraded is True
    assert status.reason == "lock_entry_missing"


def test_runtime_smoke_validates_adapter_signature_without_instantiating(monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    class Compatible:
        def __init__(self, model_path, *, devices=None, **kwargs):
            raise AssertionError("runtime smoke must not instantiate the model")

        def encode(
            self,
            sentences,
            *,
            max_length=8192,
            return_dense=True,
            return_sparse=False,
            return_colbert_vecs=False,
        ):
            raise AssertionError("runtime smoke must not encode")

    monkeypatch.setattr(dependency, "inspect_flagembedding", lambda **_kwargs: _healthy_status())
    monkeypatch.setattr(dependency, "_load_runtime_class", lambda: Compatible)

    status = dependency.require_flagembedding(runtime_import=True)

    assert status.available is True
    assert status.degraded is False


@pytest.mark.parametrize(
    ("model_class", "reason"),
    (
        (
            type(
                "MissingDevices",
                (),
                {
                    "__init__": lambda self, model_path, device=None: None,
                    "encode": lambda self,
                    sentences,
                    max_length=1,
                    return_dense=True,
                    return_sparse=False,
                    return_colbert_vecs=False: None,
                },
            ),
            "runtime_constructor_incompatible",
        ),
        (
            type(
                "MissingColbert",
                (),
                {
                    "__init__": lambda self, model_path, devices=None: None,
                    "encode": lambda self,
                    sentences,
                    max_length=1,
                    return_dense=True,
                    return_sparse=False: None,
                },
            ),
            "runtime_encode_incompatible",
        ),
    ),
)
def test_runtime_smoke_rejects_incompatible_signatures(monkeypatch, model_class, reason) -> None:
    import models.flagembedding_dependency as dependency

    monkeypatch.setattr(dependency, "inspect_flagembedding", lambda **_kwargs: _healthy_status())
    monkeypatch.setattr(dependency, "_load_runtime_class", lambda: model_class)

    with pytest.raises(dependency.FlagEmbeddingDependencyError, match=reason):
        dependency.require_flagembedding(runtime_import=True)


def test_runtime_failure_message_is_sanitized_and_has_frozen_repair_hint(monkeypatch) -> None:
    import models.flagembedding_dependency as dependency

    monkeypatch.setattr(dependency, "inspect_flagembedding", lambda **_kwargs: _healthy_status())

    def fail_import():
        raise RuntimeError("secret-canary /private/package/path")

    monkeypatch.setattr(dependency, "_load_runtime_class", fail_import)

    with pytest.raises(dependency.FlagEmbeddingDependencyError) as caught:
        dependency.require_flagembedding(runtime_import=True)

    message = str(caught.value)
    assert "runtime_import_failed" in message
    assert "RuntimeError" in message
    assert "uv sync --frozen --extra local-models" in message
    assert "secret-canary" not in message
    assert "/private/package/path" not in message

    with pytest.raises(dependency.FlagEmbeddingDependencyError) as offline:
        dependency.require_flagembedding(runtime_import=True, offline=True)
    assert "uv sync --frozen --offline --extra local-models" in str(offline.value)


def test_verifier_cli_returns_stable_exit_codes_without_raw_error(monkeypatch, capsys) -> None:
    from models.flagembedding_dependency import (
        FlagEmbeddingDependencyError,
        FlagEmbeddingStatus,
    )
    from scripts import verify_flagembedding

    failed = FlagEmbeddingStatus(
        required=True,
        available=False,
        degraded=True,
        version=None,
        expected_version="1.4.0",
        reason="runtime_import_failed",
        exception_type="RuntimeError",
    )

    def fail(**_kwargs):
        raise FlagEmbeddingDependencyError(failed, offline=True)

    monkeypatch.setattr(verify_flagembedding, "require_flagembedding", fail)
    monkeypatch.setattr(
        "sys.argv",
        ["verify_flagembedding.py", "--runtime-import", "--offline"],
    )

    assert verify_flagembedding.main() == 1
    output = capsys.readouterr()
    assert "runtime_import_failed" in output.err
    assert "uv sync --frozen --offline --extra local-models" in output.err
    assert "secret-canary" not in output.out + output.err
