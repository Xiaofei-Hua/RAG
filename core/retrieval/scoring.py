from __future__ import annotations

import math
import re


def stable_sigmoid(value: float) -> float:
    if not math.isfinite(value):
        raise ValueError("score must be finite")
    if value >= 0:
        factor = math.exp(-value)
        return 1.0 / (1.0 + factor)
    factor = math.exp(value)
    return factor / (1.0 + factor)


def finite_real(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def raw_logit_probability(value: object) -> float | None:
    result = finite_real(value)
    return stable_sigmoid(result) if result is not None else None


def probability(value: object) -> float | None:
    result = finite_real(value)
    if result is None or not 0.0 <= result <= 1.0:
        return None
    return result


def lexical_terms(text: str) -> set[str]:
    """Extract Latin word tokens and individual Chinese characters for lexical scoring."""
    return {word.casefold() for word in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", text or "")}
