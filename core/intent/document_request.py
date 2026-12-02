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
    if re.search(r"[\u3400-\u9fff]", stem):
        return stem in question and (
            len(stem) >= 4 or f"《{stem}》" in question or filename in question
        )
    return bool(title) and (
        f" {words(filename)} " in f" {text} " or (" " in title and f" {title} " in f" {text} ")
    )
