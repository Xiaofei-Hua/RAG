"""Conservative two-entity comparison queries without model-based decomposition."""

import re

from core.rag_architecture import enabled as rag_enabled


def fast_comparison_plan_enabled() -> bool:
    return rag_enabled("FAST_COMPARISON_PLAN_ENABLED")


def value_presentation_clause(clause: str) -> bool:
    """Recognize a request to print the values just compared."""
    return (
        re.fullmatch(
            r"(?:并(?:且)?|请)?(?:分别)?(?:给出|列出|提供)"
            r"(?:(?:文档|资料)(?:给出的|中的))?(?:具体)?数值"
            r"|(?:giving|listing|stating) (?:each value|both values)",
            clause.strip().rstrip("。.!！?？"),
            re.IGNORECASE,
        )
        is not None
    )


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


def typed_comparison(query: str) -> tuple[tuple[str, str], str] | None:
    """Extract only an unambiguous pair with one shared requested attribute."""
    text = " ".join(query.strip().split())
    match = re.search(
        r"(?:比较|对比)\s*(?P<a>[^，,。；;]+?)(?:和|与)(?P<b>[^，,。；;]+?)(?:记录)?的"
        r"(?P<attribute>[^，,。；;！？!?]+)",
        text,
    )
    chinese = match is not None
    if match is None:
        match = re.fullmatch(
            r"compare\s+(?:the\s+)?(?P<attribute>.+?)\s+of\s+"
            r"(?:the\s+)?(?P<a>.+?)\s+and\s+(?:the\s+)?(?P<b>[^,.;!?]+)"
            r"(?:[,;].*)?[.!?]?",
            text,
            re.IGNORECASE,
        )
    if match is None:
        return None
    a, b, attribute = (match[key].strip() for key in ("a", "b", "attribute"))
    if chinese:
        b = re.sub(r"记录$", "", b).strip()
    if not all((a, b, attribute)) or a.casefold() == b.casefold():
        return None
    if any(re.search(r"[和与及、，,;；]|\b(?:and|or)\b", entity, re.I) for entity in (a, b)):
        return None
    return (a, b), attribute


def _attribute_terms(attribute: str) -> tuple[str, ...]:
    if re.search(r"[\u4e00-\u9fff]", attribute):
        import jieba

        return tuple(
            word.casefold()
            for word in jieba.lcut(attribute)
            if word.strip() and word not in {"的", "上限", "下限", "高低", "大小"}
        )
    return tuple(
        _singular(word)
        for word in re.findall(r"[a-z0-9]+", attribute.casefold())
        if word not in {"the", "a", "an", "of", "upper", "lower", "limit", "limits"}
    )


def _singular(word: str) -> str:
    if word.endswith("ies"):
        return word[:-3] + "y"
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def comparison_witness(
    content: str, anchor: str, attribute: str, peers: tuple[str, ...] = ()
) -> bool:
    """Require a subject-owned attribute block, not entity co-occurrence."""
    attributes = re.split(r"\s+and\s+", attribute, flags=re.IGNORECASE)
    terms = [_attribute_terms(part.strip()) for part in attributes]
    if not all(terms):
        return False
    continuation_terms = tuple(term for group in terms for term in group)
    return all(
        any(
            _owned_attribute_clauses(
                content,
                anchor,
                part.strip(),
                peers,
                group,
                continuation_terms=continuation_terms,
                include_absence=True,
            )
        )
        for part, group in zip(attributes, terms)
    )


def _owned_attribute_clauses(
    content, anchor, attribute, peers, terms, *, continuation_terms=(), include_absence=False
):
    chinese = bool(re.search(r"[\u4e00-\u9fff]", attribute))
    subjects = sorted(set((anchor, *peers)), key=len, reverse=True)
    patterns = {
        subject: re.compile(
            r"^(?:the\s+)?"
            + re.escape(subject.casefold())
            + (r"(?![a-z0-9_])" if subject[-1:].isascii() else "")
        )
        for subject in subjects
        if subject
    }
    mentions = {
        name: re.compile(
            (r"(?<![a-z0-9_])" if name[:1].isascii() else "")
            + re.escape(name.casefold())
            + (r"(?![a-z0-9_])" if name[-1:].isascii() else "")
        )
        for name in subjects
        if name
    }
    owner = None
    for clause in re.split(r"[。！？!?；;，,\n]+|(?<!\d)\.(?:\s|$)|\s+and\s+", content.casefold()):
        clause = clause.strip(" \t#*-:：\"'“”")
        if not clause:
            continue
        subject = next((name for name, pattern in patterns.items() if pattern.match(clause)), None)
        if subject is not None:
            owner = subject
        elif owner is not None:
            start = re.sub(r"^(?:the|a|an)\s+", "", clause)
            if owner == anchor and start.startswith("固件版本"):
                versions = re.findall(
                    r"(?<![a-z0-9_])v\d+(?:\.\d+)*(?![a-z0-9_.])", anchor.casefold()
                )
                if len(versions) == 1:
                    assigned = re.fullmatch(r"固件版本\s*(?:为|是|:|：)\s*(v\d+(?:\.\d+)*)", start)
                    if assigned is None or assigned[1] != versions[0]:
                        owner = None
                        continue
            field_led = any(
                start.startswith(term) for term in (*terms, *continuation_terms)
            ) or bool(
                re.match(
                    r"(?:(?:启动输入功率|硬件型号|固件版本|待机输入功率)\s*(?=为|是|:|：|[+−-]?\d)|"
                    r"允许|测试|输入|在|当|额定|标称|满载|轻载|空载|连续|最大|最小|"
                    r"本(?:记录|说明|文档|资料)|未提供|未给出|未记录|没有|不包含)",
                    start,
                )
                if chinese
                else re.match(r"(?:at|under|no|not|missing)\b", start)
                or include_absence
                and re.fullmatch(
                    r"(?:static pressure setting|supply voltage)\s*(?:is|are|:)\s*"
                    r"[+−-]?\d+(?:\.\d+)?\s*(?:pa|v)",
                    start,
                )
            )
            if not field_led:
                owner = None
                continue
        if owner != anchor:
            continue
        body = clause[patterns[subject].match(clause).end() :] if subject else clause
        if any(name != owner and pattern.search(body) for name, pattern in mentions.items()):
            owner = None
            continue
        if chinese and "的" in body:
            before, after = body.rsplit("的", 1)
            if (
                all(term in after for term in terms)
                and (before or subject is None)
                and owner.casefold() not in before
                and not before.endswith(("下", "时", "内"))
                and not re.match(r"^(?:本|该|当前)", before)
            ):
                owner = None
                continue
        if chinese:
            supported = all(term in clause for term in terms)
        else:
            words = {_singular(word) for word in re.findall(r"[a-z0-9]+", clause)}
            missing = include_absence and re.match(r"^(?:no|not|missing)\b", clause)
            supported = all(term in words for term in terms if not (missing and term == "recorded"))
        if supported:
            yield clause


def condition_guidance_needed(query: str, context: str) -> bool:
    """Select the condition reminder only for two attributed numeric records."""
    parsed = typed_comparison(query)
    if parsed is None or re.search(
        r"(?:相同|同一|同等)[^，,。；;！？!?]{0,16}(?:条件|工况|下|时)"
        r"|\b(?:under|at|in)\s+(?:the\s+)?(?:same|identical)\b",
        query,
        re.IGNORECASE,
    ):
        return False
    anchors, attribute = parsed
    terms = _attribute_terms(attribute)
    if not terms:
        return False
    chinese = bool(re.search(r"[\u4e00-\u9fff]", attribute))
    separator = r"\s*(?:的)?\s*" if chinese else r"\s+"
    phrase = separator.join(re.escape(term) for term in terms)
    numeric = re.compile(
        phrase + r"\s*(?:范围)?\s*(?:(?:为|是|:|：|=|is|are)\s*)?" r"(?:(?:零下|负)\s*)?[+−-]?\d",
        re.IGNORECASE,
    )
    for anchor in anchors:
        for clause in _owned_attribute_clauses(context, anchor, attribute, anchors, terms):
            if re.search(r"未提供|未给出|未记录|没有|不包含|\b(?:not|no|missing)\b", clause):
                continue
            normalized = (
                clause
                if chinese
                else re.sub(r"[a-z0-9]+", lambda match: _singular(match[0]), clause)
            )
            if numeric.search(normalized):
                break
        else:
            return False
    return True
