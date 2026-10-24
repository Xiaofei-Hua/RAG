"""FlagEmbedding installation and adapter-contract verification.

The lightweight probe uses only the standard library. Runtime verification imports
``BGEM3FlagModel`` but never instantiates it, loads model weights, or accesses the network.
"""

from __future__ import annotations

import inspect
import re
from dataclasses import dataclass, replace
from enum import Enum
from importlib import metadata
from pathlib import Path
from typing import Any

__all__ = [
    "FlagEmbeddingDependencyError",
    "FlagEmbeddingReason",
    "FlagEmbeddingStatus",
    "inspect_flagembedding",
    "require_flagembedding",
]

FLAGEMBEDDING_LOCK_PATH = Path(__file__).resolve().parents[1] / "uv.lock"
_DISTRIBUTION_NAME = "FlagEmbedding"
_PACKAGE_NAME = "flagembedding"
_PAYLOADS = (
    ("FlagEmbedding/__init__.py", "missing_init_payload"),
    ("FlagEmbedding/inference/embedder/encoder_only/m3.py", "missing_m3_payload"),
)
_PACKAGE_BLOCK = re.compile(
    r"^\[\[package\]\]\s*$\n(?P<body>.*?)(?=^\[\[package\]\]\s*$|\Z)",
    re.MULTILINE | re.DOTALL,
)
_NAME_LINE = re.compile(r'^name\s*=\s*"(?P<value>[^"]+)"\s*$', re.MULTILINE)
_VERSION_LINE = re.compile(r'^version\s*=\s*"(?P<value>[^"]+)"\s*$', re.MULTILINE)
_SAFE_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.!+_-]{0,127}$")
_SAFE_EXCEPTION_TYPE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_CONSTRUCTOR_PARAMETERS = frozenset({"devices"})
_ENCODE_PARAMETERS = frozenset(
    {"max_length", "return_dense", "return_sparse", "return_colbert_vecs"}
)


class FlagEmbeddingReason(str, Enum):
    NOT_REQUIRED = "not_required"
    LOCK_MISSING = "lock_missing"
    LOCK_UNREADABLE = "lock_unreadable"
    LOCK_ENTRY_MISSING = "lock_entry_missing"
    LOCK_VERSION_UNREADABLE = "lock_version_unreadable"
    MISSING_DISTRIBUTION = "missing_distribution"
    DISTRIBUTION_UNREADABLE = "distribution_unreadable"
    VERSION_UNREADABLE = "version_unreadable"
    VERSION_MISMATCH = "version_mismatch"
    MISSING_FILE_RECORD = "missing_file_record"
    FILE_RECORD_UNREADABLE = "file_record_unreadable"
    PAYLOAD_PATH_ERROR = "payload_path_error"
    MISSING_INIT_PAYLOAD = "missing_init_payload"
    MISSING_M3_PAYLOAD = "missing_m3_payload"
    RUNTIME_IMPORT_FAILED = "runtime_import_failed"
    RUNTIME_CLASS_UNAVAILABLE = "runtime_class_unavailable"
    RUNTIME_CONSTRUCTOR_INCOMPATIBLE = "runtime_constructor_incompatible"
    RUNTIME_ENCODE_INCOMPATIBLE = "runtime_encode_incompatible"


@dataclass(frozen=True)
class FlagEmbeddingStatus:
    required: bool
    available: bool | None
    degraded: bool
    version: str | None
    expected_version: str | None
    reason: str | None
    exception_type: str | None


class FlagEmbeddingDependencyError(ImportError):
    """Sanitized dependency error with the structured status attached."""

    def __init__(self, status: FlagEmbeddingStatus, *, offline: bool = False) -> None:
        self.status = status
        command = (
            "uv sync --frozen --offline --extra local-models"
            if offline
            else "uv sync --frozen --extra local-models"
        )
        details = f"reason={status.reason or 'unknown'}"
        if status.exception_type:
            details += f", exception={status.exception_type}"
        super().__init__(
            f"FlagEmbedding dependency verification failed ({details}). "
            f"Rebuild the locked local environment with `{command}`; do not install it "
            "separately with pip."
        )


def _exception_type(exc: BaseException) -> str:
    name = type(exc).__name__
    return name if _SAFE_EXCEPTION_TYPE.fullmatch(name) else "Exception"


def _unavailable(
    reason: FlagEmbeddingReason | str,
    *,
    version: str | None = None,
    expected_version: str | None = None,
    exc: BaseException | None = None,
) -> FlagEmbeddingStatus:
    return FlagEmbeddingStatus(
        required=True,
        available=False,
        degraded=True,
        version=version,
        expected_version=expected_version,
        reason=reason.value if isinstance(reason, FlagEmbeddingReason) else reason,
        exception_type=_exception_type(exc) if exc is not None else None,
    )


def _locked_version(lock_path: Path) -> tuple[str | None, FlagEmbeddingStatus | None]:
    try:
        content = lock_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        return None, _unavailable(FlagEmbeddingReason.LOCK_MISSING, exc=exc)
    except (OSError, UnicodeError) as exc:
        return None, _unavailable(FlagEmbeddingReason.LOCK_UNREADABLE, exc=exc)

    for match in _PACKAGE_BLOCK.finditer(content):
        body = match.group("body")
        name_match = _NAME_LINE.search(body)
        if (
            name_match is None
            or name_match.group("value").lower().replace("_", "-") != _PACKAGE_NAME
        ):
            continue
        version_match = _VERSION_LINE.search(body)
        if version_match is None or not _SAFE_VERSION.fullmatch(version_match.group("value")):
            return None, _unavailable(FlagEmbeddingReason.LOCK_VERSION_UNREADABLE)
        return version_match.group("value"), None
    return None, _unavailable(FlagEmbeddingReason.LOCK_ENTRY_MISSING)


def inspect_flagembedding(
    *,
    required: bool = True,
    lock_path: str | Path | None = None,
) -> FlagEmbeddingStatus:
    """Inspect the locked distribution and payload without importing FlagEmbedding."""
    if not required:
        return FlagEmbeddingStatus(
            required=False,
            available=None,
            degraded=False,
            version=None,
            expected_version=None,
            reason=FlagEmbeddingReason.NOT_REQUIRED.value,
            exception_type=None,
        )

    expected_version, lock_error = _locked_version(
        Path(lock_path) if lock_path is not None else FLAGEMBEDDING_LOCK_PATH
    )
    if lock_error is not None:
        return lock_error

    try:
        distribution = metadata.distribution(_DISTRIBUTION_NAME)
    except metadata.PackageNotFoundError as exc:
        return _unavailable(
            FlagEmbeddingReason.MISSING_DISTRIBUTION,
            expected_version=expected_version,
            exc=exc,
        )
    except Exception as exc:  # damaged metadata providers must fail closed
        return _unavailable(
            FlagEmbeddingReason.DISTRIBUTION_UNREADABLE,
            expected_version=expected_version,
            exc=exc,
        )

    try:
        version = distribution.version
    except Exception as exc:
        return _unavailable(
            FlagEmbeddingReason.VERSION_UNREADABLE,
            expected_version=expected_version,
            exc=exc,
        )
    if not isinstance(version, str) or not _SAFE_VERSION.fullmatch(version):
        return _unavailable(
            FlagEmbeddingReason.VERSION_UNREADABLE,
            expected_version=expected_version,
        )
    if version != expected_version:
        return _unavailable(
            FlagEmbeddingReason.VERSION_MISMATCH,
            version=version,
            expected_version=expected_version,
        )

    try:
        files = distribution.files
    except Exception as exc:
        return _unavailable(
            FlagEmbeddingReason.FILE_RECORD_UNREADABLE,
            version=version,
            expected_version=expected_version,
            exc=exc,
        )
    if files is None:
        return _unavailable(
            FlagEmbeddingReason.MISSING_FILE_RECORD,
            version=version,
            expected_version=expected_version,
        )
    try:
        recorded = {str(item).replace("\\", "/"): item for item in files}
    except Exception as exc:
        return _unavailable(
            FlagEmbeddingReason.FILE_RECORD_UNREADABLE,
            version=version,
            expected_version=expected_version,
            exc=exc,
        )

    for relative, missing_reason in _PAYLOADS:
        record = recorded.get(relative)
        if record is None:
            return _unavailable(
                missing_reason,
                version=version,
                expected_version=expected_version,
            )
        try:
            exists = Path(distribution.locate_file(record)).is_file()
        except Exception as exc:
            return _unavailable(
                FlagEmbeddingReason.PAYLOAD_PATH_ERROR,
                version=version,
                expected_version=expected_version,
                exc=exc,
            )
        if not exists:
            return _unavailable(
                missing_reason,
                version=version,
                expected_version=expected_version,
            )

    return FlagEmbeddingStatus(
        required=True,
        available=True,
        degraded=False,
        version=version,
        expected_version=expected_version,
        reason=None,
        exception_type=None,
    )


def _load_runtime_class() -> Any:
    from FlagEmbedding import BGEM3FlagModel

    return BGEM3FlagModel


def _inspect_runtime_contract(status: FlagEmbeddingStatus) -> FlagEmbeddingStatus:
    try:
        model_class = _load_runtime_class()
    except Exception as exc:
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_IMPORT_FAILED.value,
            exception_type=_exception_type(exc),
        )
    if not callable(model_class):
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_CLASS_UNAVAILABLE.value,
        )
    try:
        constructor_parameters = set(inspect.signature(model_class.__init__).parameters)
    except (TypeError, ValueError) as exc:
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_CONSTRUCTOR_INCOMPATIBLE.value,
            exception_type=_exception_type(exc),
        )
    if not _CONSTRUCTOR_PARAMETERS.issubset(constructor_parameters):
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_CONSTRUCTOR_INCOMPATIBLE.value,
        )

    encode = getattr(model_class, "encode", None)
    if not callable(encode):
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_ENCODE_INCOMPATIBLE.value,
        )
    try:
        encode_parameters = set(inspect.signature(encode).parameters)
    except (TypeError, ValueError) as exc:
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_ENCODE_INCOMPATIBLE.value,
            exception_type=_exception_type(exc),
        )
    if not _ENCODE_PARAMETERS.issubset(encode_parameters):
        return replace(
            status,
            available=False,
            degraded=True,
            reason=FlagEmbeddingReason.RUNTIME_ENCODE_INCOMPATIBLE.value,
        )
    return status


def require_flagembedding(
    *,
    runtime_import: bool = False,
    required: bool = True,
    lock_path: str | Path | None = None,
    offline: bool = False,
) -> FlagEmbeddingStatus:
    """Return a healthy status or raise a sanitized actionable ImportError."""
    status = inspect_flagembedding(required=required, lock_path=lock_path)
    if not required:
        return status
    if status.available is True and runtime_import:
        status = _inspect_runtime_contract(status)
    if status.available is not True:
        raise FlagEmbeddingDependencyError(status, offline=offline)
    return status
