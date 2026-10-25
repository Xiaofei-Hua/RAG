"""Conservative request selection for optional answer instructions."""

import re

from core.retrieval.comparison import typed_comparison


def comparison_instruction_applicable(question: str) -> bool:
    """Recognize only direct, positive, single-attribute comparisons."""
    text = " ".join(question.strip().split())
    if any(char in text for char in "'\"“”‘’" + chr(96)):
        return False
    if re.search(r"[这那该](?:句话|个句子|条指令|个短语)", text):
        return False
    if re.search(
        r"(?:不要|无需|无须|不必|不用|勿|别)[^。！？!?，,；;]*(?:比较|对比)"
        r"|\b(?:do\s+not|never|not|without|instead\s+of)\b"
        r"[^.!?;,]*\b(?:compare|comparing|comparison)\b",
        text,
        re.IGNORECASE,
    ):
        return False
    command = re.sub(
        r"^[将把]\s*单位\s*(?:统一|换算)(?:为|成|到)[^。！？!?，,；;]+[，,]\s*",
        "",
        text,
    )
    if not re.match(r"^(?:请\s*)?(?:比较|对比)|^compare\s+", command, re.IGNORECASE):
        return False
    parsed = typed_comparison(command)
    if parsed is None:
        return False
    return re.search(r"[和与及、并/／]|\b(?:and|or)\b", parsed[1], re.IGNORECASE) is None
