"""Return conservative output-language hints from the original question."""

import re

_QUOTED = re.compile(r""""[^"]*"|“[^”]*”|‘[^’]*’|(?<!\w)'[^']*'(?!\w)""")
_INSTRUCTION = re.compile(
    r"(?:^|[.!?。！？;；,，\n:：])\s*"
    r"(?:(?:please\s+)?(?:answer|respond|reply)\s+in\s+|(?:请)?(?:用|使用|以))"
    r"([^.!?。！？;；,，\n:：]*)",
    re.IGNORECASE,
)
_EXPLICIT = re.compile(
    r"(?:(english|chinese|spanish)(?:\s+please)?|"
    r"(英文|英语|中文|汉语|西班牙语)\s*(?:回答|作答|回复))",
    re.IGNORECASE,
)
_UNRESOLVED_REQUEST = re.compile(
    r"\b(?:answer|respond|reply|use|write|give|provide|output|say|translat(?:e|ion)|language)\b|"
    r"回答|回复|作答|输出|写|翻译|语言|(?:用|使用|以).{0,20}(?:语|文)",
    re.IGNORECASE,
)
_ENGLISH_MAIN = re.compile(
    r"(?:please\s+)?(?:"
    r"(?:what|which|who|where|when|why|how(?:\s+long)?)\s+"
    r"(?:is|are|was|were|do|does|did|can|could|would|will|should|has|have)\b|"
    r"(?:can|could|would|will)\s+you\b|"
    r"(?:compare|list|describe|explain)\s+(?:the|how|why|whether)\b)",
    re.IGNORECASE,
)


def answer_language_hint(question: str) -> str | None:
    """Prefer explicit unambiguous targets; leave other languages unspecified."""
    if "```" in question or "~~~" in question:
        return None
    text = _QUOTED.sub(" ", question).strip()
    targets = set()
    for instruction in _INSTRUCTION.finditer(text):
        target = _EXPLICIT.fullmatch(instruction.group(1).strip())
        if target is None:
            return None
        name = (target.group(1) or target.group(2)).lower()
        if name in {"spanish", "西班牙语"}:
            targets.add("西班牙语")
        else:
            targets.add("英语" if name in {"english", "英文", "英语"} else "中文")
    unresolved = "".join(
        part
        if re.search(r"\bin\b", part, re.IGNORECASE)
        else re.sub(r"\bsay(?=\s+(?:which|what|whether|how)\b)", " ", part, flags=re.IGNORECASE)
        for part in re.split(r"([.!?。！？;；,，\n])", _INSTRUCTION.sub(" ", text))
    )
    if _UNRESOLVED_REQUEST.search(unresolved):
        return None
    if targets:
        return next(iter(targets)) if len(targets) == 1 else None
    if re.match(r"according\s+to\b", text, re.IGNORECASE):
        parts = re.split(r"[,，]", text, maxsplit=1)
        if len(parts) != 2:
            return None
        text = parts[1].strip()
    return "英语" if _ENGLISH_MAIN.match(text) else None
