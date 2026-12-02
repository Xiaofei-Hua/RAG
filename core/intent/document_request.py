"""Recognize explicit requests to consult a named record."""

import re
from pathlib import PurePath
from unicodedata import normalize

_LOOKUP = re.compile(
    r"^\s*(?:(?:请|麻烦)(?:帮我)?)?(?:根据|依据|按照|参照|查看|查阅|查询|参考|阅读|查|读|用)\s*"
    r"(?:文档|文件|资料)?\s*《[^《》\n]{1,180}》|"
    r"^\s*(?:please\s+)?(?:according to|based on|look up in|consult|read|check|from|in|using|use)\s+"
    r"(?:the\s+)?[^,;!?，；！？\n]{1,180}?\.(?:txt|md|pdf|docx|pptx|html?)\b",
    re.I,
)
_COMPOUND = re.compile(
    r"并|同时|接着|然后|再(?:帮|把|用|实际|登记|发)|计算器|换算|调用|"
    r"\b(?:and|then|also|calculate|calculator|convert|send|email|post|schedule|upload|delete)\b",
    re.I,
)


_EXTENSION = r"\.(?:txt|md|pdf|docx?|pptx?|xlsx?|csv|html?)"
_NAMED_FILE = re.compile(
    r"(?:\b(?:according to|based on|from|in|using|read|consult|check)\s+(?:the\s+)?|[《“\x22])"
    r"([^《》“”\x22,;!?，；！？\n]{1,180}?" + _EXTENSION + r")(?=$|[\s》”\x22.,;!?，。；！？])",
    re.I,
)


def explicit_document_query(question: str) -> bool:
    return isinstance(question, str) and _LOOKUP.search(question) is not None


def simple_document_question(question: str) -> bool:
    return question.rstrip().endswith(("?", "？")) and not _COMPOUND.search(question)


def mentions_source(question: str, source: str) -> bool:
    """Match a complete filename or a sufficiently distinctive complete title."""

    def words(text):
        return re.sub(r"[\W_]+", " ", normalize("NFKC", text).casefold()).strip()

    filename = PurePath(source).name
    stem = PurePath(filename).stem
    if len(stem) < 2:
        return False
    text, title = words(question), words(stem)
    if re.search(_EXTENSION + r"\b", question, re.I):
        return any(
            name.strip().casefold() == filename.casefold() for name in _NAMED_FILE.findall(question)
        )
    quoted = re.findall(r"《([^《》]+)》", question)
    if quoted:
        return any(words(name) in {words(filename), title} for name in quoted)
    if re.search(r"[\u3400-\u9fff]", stem):
        return filename in question
    return bool(title) and (
        f" {words(filename)} " in f" {text} " or (" " in title and f" {title} " in f" {text} ")
    )


def complete_named_source(question, records):
    """Recognize a fully retained published document within even the smallest generation budget."""
    from core.retrieval.evidence import prepare_evidence
    from documents.document_registry import get_document_registry

    if (
        not records
        or not explicit_document_query(question)
        or not simple_document_question(question)
    ):
        return False
    source = records[0]["source"]
    if not source or not mentions_source(question, source) or PurePath(source).name != source:
        return False
    if len(re.findall(r"\.(?:txt|md|pdf|docx|pptx|html?)\b", question, re.I)) != 1:
        return False
    ids = set()
    chunks = {}
    for item in records:
        meta = item["metadata"]
        if (
            item["source"] != source
            or item.get("degraded")
            or not item.get("content")
            or any(
                meta.get(key)
                for key in (
                    "child_evidence",
                    "expanded_from_child",
                    "is_memory",
                    "correction_id",
                    "tool_call_id",
                    "raptor_node_id",
                    "visual_id",
                )
            )
        ):
            return False
        ids.add(
            tuple(meta.get(key) for key in ("document_id", "file_hash", "ingestion_generation"))
        )
        chunks[meta.get("chunk_id")] = item["content"]
    if len(ids) != 1 or None in chunks or not all(next(iter(ids))) or len(chunks) != len(records):
        return False
    packed = prepare_evidence(records, token_budget=256)
    return (
        not packed["truncated"]
        and not packed["degraded"]
        and packed["evidence"] == records
        and get_document_registry().covers_published_file(source, *ids.pop(), chunks)
    )
