"""Conservative two-entity comparison queries without model-based decomposition."""

import re


def comparison_facets(query: str) -> tuple[str, ...]:
    """Return two complete entity/relation queries, or leave ambiguous input unchanged."""
    patterns = (
        r"(?:who|which|what)\s+(?P<relation>.+?),\s*(?P<a>.+?)\s+or\s+(?P<b>.+?)",
        r"(?:are|were|is|have|has|do|does|did)\s+(?P<a>.+?)\s+and\s+(?P<b>.+?)\s+both\s+(?P<relation>.+?)",
        r"(?:who|which|what)\s+(?P<relation>.+?)\s+both\s+(?P<a>.+?)\s+and\s+(?P<b>.+?)",
        r"(?:among|in between)\s+(?P<a>.+?)\s+and\s+(?P<b>.+?)\s+(?:who|which)\s+(?P<relation>.+?)",
    )
    text = " ".join(query.strip().rstrip("?.!").split())
    for pattern in patterns:
        match = re.fullmatch(pattern, text, flags=re.IGNORECASE)
        if match is None:
            continue
        a, b, relation = (match[name].strip() for name in ("a", "b", "relation"))
        if a.casefold() == b.casefold() or any(
            ("," in entity or re.search(r"\b(?:and|or)\b", entity, flags=re.IGNORECASE))
            for entity in (a, b)
        ):
            return ()
        return (f"{a} {relation}", f"{b} {relation}")
    return ()
