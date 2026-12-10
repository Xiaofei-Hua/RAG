"""Immutable, hash-verified originals stored under server-owned identities."""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path

DOCUMENT_ASSET_DIR = os.getenv("DOCUMENT_ASSET_DIR", "./data/document_originals")
_EXTENSIONS = {".md", ".txt", ".pdf", ".docx", ".pptx", ".html", ".htm"}


def original_path(document: dict) -> Path:
    identity, digest = document["id"], document["file_hash"]
    extension = Path(document["filename"]).suffix.lower()
    if (
        not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", identity)
        or not re.fullmatch(r"[a-f0-9]{64}", digest)
        or extension not in _EXTENSIONS
    ):
        raise ValueError("Invalid original identity")
    root = Path(DOCUMENT_ASSET_DIR).resolve()
    expected = root / identity / f"{digest}{extension}"
    target = expected.resolve()
    if target != expected:
        raise ValueError("Original path escapes storage")
    return target


def original_available(document: dict) -> bool:
    try:
        return original_path(document).is_file()
    except (KeyError, ValueError, OSError):
        return False


def save_original(document: dict, content: bytes) -> Path:
    if hashlib.sha256(content).hexdigest() != document["file_hash"]:
        raise ValueError("Original content hash mismatch")
    target = original_path(document)
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".original-", dir=target.parent)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        directory = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return target


def read_original(document: dict) -> bytes:
    content = original_path(document).read_bytes()
    if hashlib.sha256(content).hexdigest() != document["file_hash"]:
        raise ValueError("Original content hash mismatch")
    return content


def remove_original(document: dict) -> None:
    if not re.fullmatch(r"[a-f0-9]{64}", document.get("file_hash", "")):
        return  # 未保留原件的遗留记录不构造路径。
    original_path(document).unlink(missing_ok=True)
