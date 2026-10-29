"""Verify narrow source-only claims against retained evidence metadata."""

import re

from utils.log_utils import log

_SOURCE_ONLY = re.compile(
    r"(?:依据\s*[:：]\s*)?\[证据\s*([0-9]+)\s*\]\s*来源\s*=\s*" r"([\w.-]+\.[A-Za-z0-9]{1,10})"
)


def source_mapping_verdict(claim, evidence):
    """Return a metadata verdict, or None to retain the model path."""
    try:
        match = _SOURCE_ONLY.fullmatch(claim.strip())
        if match is None or not isinstance(evidence, list) or not evidence:
            return None
        from agent.eval.judge import JudgeVerdict
        from core.retrieval.evidence import _escape_field

        sources = []
        for item in evidence:
            source = item.get("source") if isinstance(item, dict) else None
            if not isinstance(source, str) or not source.strip() or source != _escape_field(source):
                return None
            sources.append(source)
        number = int(match[1])
        if not 1 <= number <= len(sources):
            return JudgeVerdict(False, f"声明引用的证据{number}不在本次保留资料的编号范围内。")
        supported = sources[number - 1] == match[2]
        rationale = (
            f"本次保留证据{number}的来源名称与声明一致。"
            if supported
            else f"本次保留证据{number}的实际来源名称与声明不一致。"
        )
        return JudgeVerdict(supported, rationale)
    except Exception as exc:
        log.debug("Source mapping unavailable: {}", type(exc).__name__)
        return None
