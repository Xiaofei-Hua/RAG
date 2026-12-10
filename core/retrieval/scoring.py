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


def rerank_probability(metadata: dict) -> float | None:
    """Decode a measured score once, preserving the legacy unmarked logit contract."""
    value = metadata.get("rerank_score")
    if metadata.get("rerank_output_space") == "probability":
        return probability(value)
    return raw_logit_probability(value)


def lexical_terms(text: str) -> set[str]:
    """Extract Latin word tokens and individual Chinese characters for lexical scoring."""
    return {word.casefold() for word in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", text or "")}


def reciprocal_rank_fusion(channels, identity, k=60, *, rank=None, ties_by_identity=False):
    """Return (fused score, first item) pairs for preweighted channel rankings."""
    folded = {}
    for items, weight in channels:
        if not weight:
            continue
        for position, item in enumerate(items, 1):
            key = identity(item)
            contribution = weight / (k + (rank(item) if rank else position))
            if key in folded:
                score, first = folded[key]
                folded[key] = (score + contribution, first)
            else:
                folded[key] = (contribution, item)
    if ties_by_identity:
        return [folded[key] for key in sorted(folded, key=lambda key: (-folded[key][0], key))]
    return sorted(folded.values(), key=lambda pair: pair[0], reverse=True)
