"""Fresh publication checks shared by retrieval and context preparation."""

from __future__ import annotations

from dataclasses import dataclass

from utils.log_utils import log


@dataclass(frozen=True)
class PublicationSelection:
    documents: list
    available: bool
    removed: int
    reason: str | None = None


class PublicationUnavailable(RuntimeError):
    pass


def select_visible(documents, *, metadata=None) -> PublicationSelection:
    from documents.document_registry import get_document_registry

    try:
        get_metadata = metadata or (lambda document: document.metadata)
        flags = get_document_registry().visible_metadata([get_metadata(d) for d in documents])
        kept = [doc for doc, flag in zip(documents, flags, strict=True) if flag]
        removed = len(documents) - len(kept)
        return PublicationSelection(
            kept, True, removed, "publication_filtered" if removed else None
        )
    except Exception as exc:
        log.warning("Document publication unavailable: {}", type(exc).__name__)
        return PublicationSelection([], False, len(documents), "publication_unavailable")
