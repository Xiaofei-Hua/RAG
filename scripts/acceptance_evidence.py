"""Evaluate single-attribute information gaps against the published answer and excerpts."""

from __future__ import annotations

import re
import unicodedata

_REFERENCE = re.compile(r"\[([^\[\]\n]+)\]")
_QUOTE = re.compile(r""""([^"]+)"|“([^”]+)”|「([^」]+)」|(?<!\w)'([^']+)'(?!\w)""")
_MISSING = re.compile(
    r"(?:未|没有|并未)(?:明确|直接|具体)?(?:提供|说明|给出|列出|提及|包含|标明|注明|记载|记录|披露)"
    r"|未知|不详|(?:无法|不能)(?:从[^,。]{1,32}中)?(?:确认|确定|得知|推断)"
    r"|\b(?:not (?:explicitly )?(?:specified|provided|stated|listed|given|mentioned|documented|available)"
    r"|(?:does|do|did) not (?:explicitly )?(?:specify|give|establish|include|provide|state|mention|list)"
    r"|unknown|unspecified|cannot be (?:determined|confirmed|established))\b"
)
_VALUE = re.compile(
    r"\d|[一二两三四五六七八九十百千万]+(?:个?月|天|周|年|元|级|小时)"
    r"|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twelve|twenty|lifetime)\b"
)
_FOOTER = re.compile(
    r"^>\s*(?:提示:(?:部分)?声明尚未完成依据核验,请核对原始资料。"
    r"|(?:i\ufe0f?\s*)?本回答由ai系统生成,仅供参考,请以原始资料为准。)$"
)
_REFUSALS = {
    "无法回答",
    "现有资料不足以可靠回答该问题,请补充更具体的范围或相关文档。",
    "i could not find relevant evidence in the available records.",
    "未在知识库中找到与该问题直接相关的依据。\n建议:\n1. 提供更多细节或换一种表述;"
    "\n2. 上传相关文档扩充知识库;\n3. 联系相关人员。",
}


def _normalize(text):
    return unicodedata.normalize("NFKC", text).casefold().strip()


def _target(query):
    """Extract one subject and one attribute without relying on the serving model."""
    question = " ".join(_normalize(query).rstrip("?").split())
    cn = re.fullmatch(
        r"([^,、]{1,80})的([^,、]{2,45}?)(?:是|为)?(?:什么|多少|几)[\u4e00-\u9fff]{0,6}",
        question.rsplit(",", 1)[-1],
    )
    if cn:
        return cn.groups()
    en = re.fullmatch(
        r"(?:what|which) (?:is |are )?(?:the )?(.{2,70}?) (?:of|for) (?:the )?(.{1,90}?)"
        r"(?: according to .+)?",
        question,
    )
    if en:
        return en[2], en[1]
    return None


def _resolve(label, sources):
    index = re.fullmatch(r"(?:证据\s*)?(\d{1,6})", label)
    if index:
        n = int(index[1])
        return sources[n - 1] if 1 <= n <= len(sources) else None
    named = [s for s in sources if _normalize(s.get("source", "")) == label]
    return named[0] if len(named) == 1 else None


def _about(subject, source):
    # 标题和型号在原文中可能分开出现，型号要完整匹配。
    original = _normalize(source["source"] + " " + source["content"])
    parts = re.findall(r"[\u4e00-\u9fff]+|[a-z0-9]+(?:-[a-z0-9]+)*", subject)
    return bool(parts) and all(
        re.search(rf"(?<![a-z0-9]){re.escape(part)}(?![a-z0-9])", original)
        if part.isascii()
        else part in original
        for part in parts
    )


def _compact(text):
    return "".join(text.split())


def _english_fact(clause, content, subject):
    # 量值连同谓词、单位在同一句内定位。非量值补充允许被动语态与分词变形。
    fact = re.sub(r"^(?:the )?[\w -]{1,48} (?:states?|says?|shows?) that ", "", clause)
    fact = re.sub(rf"^(?:the )?{re.escape(subject)} ", "", fact)
    measured = _VALUE.search(fact)
    words = set(re.findall(r"[a-z]+", fact)) - {"a", "the", "be", "should"}
    negative = {"never", "not", "no", "without"}
    for sentence in re.split(r"(?<!\d)\.|\.(?!\d)|[!?;]", content):
        original = set(re.findall(r"[a-z]+", sentence))
        if (words & negative) != (original & negative):
            continue
        if measured:
            if re.match(r"[a-z]+ ", fact) and re.search(rf"\b{re.escape(fact)}\b", sentence):
                return True
            continue
        if len(words) >= 2 and all(
            word in original
            or (word.endswith("ed") and word[:-1] in original)
            or (word.endswith("ing") and word[:-3] + "e" in original)
            for word in words
        ):
            return True
    return False


def _supported_fact(clause, content, subject):
    if clause.isascii():
        return _english_fact(clause, content, subject)
    # 邻近事实必须连同主体和数值一起命中，不能只核对数字。
    original = _compact(content).replace("的", "")
    fact = re.sub(r"^[^为是\d]{0,24}(?:记录|说明|提到|给出)(?:了)?", "", clause)
    fact = re.sub(r"^并?(?:提及)?设有", "", fact)
    fact = _compact(fact).replace("的", "")
    if len(fact) >= 3 and fact in original:
        return True
    # 允许省去属性中间的限定词，仍要求同一原句中的主体、属性末尾、数值和单位。
    label, _, value = fact.partition("为")
    return bool(
        value
        and value[0].isdigit()
        and len(label) >= 4
        and re.search(
            re.escape(label[:2]) + r"[\u4e00-\u9fff]{0,6}" + re.escape(label[2:] + "为" + value),
            original,
        )
    )


def _same_target(clause, subject, field):
    # 属性不能只作为另一属性的前缀，例如问题问价格而答案只说折扣未知。
    before, _, tail = clause.partition(field)
    if field.isascii():
        if before and before[-1].isalnum():
            return False
        named = re.match(r" (?:of|for) (?:the )?(.+?)(?: is | was | cannot |$)", tail)
        if named:
            return _compact(named[1]) == _compact(subject)
        return not tail or bool(re.match(r" (?:is|was|cannot|in|remains|not)\b", tail))
    if before.endswith("的") and not (
        _compact(subject) in _compact(before) or before.endswith(("所问的", "该设备的"))
    ):
        return False
    return bool(
        re.fullmatch(
            r"(?:信息|情况|数据|详情|参数)?(?:是|为)?(?:未知|不详|多少.{0,5}|什么|几.{0,5})?",
            tail.strip(),
        )
        or _MISSING.match(tail.strip())
    )


def _check_claim(text, target, content):
    """Return True for a gap, None for context only, False for an invalid assertion."""
    subject, field = target
    for match in _QUOTE.finditer(text):
        if _compact(match[match.lastindex]) not in _compact(content):
            return False
    found = False
    for part in re.split(
        r"[,。;!?\n]|(?<!\d)\.|\.(?!\d)|\b(?:but|however|yet|and)\b|但(?:是)?|而且|且", text
    ):
        clause = part.strip(' *:"“”「」')
        if not clause:
            continue
        missing = _MISSING.search(clause)
        # 不把原问题中的型号数字当作回答值。
        rest = (
            clause.replace(subject, "")
            if subject.isascii()
            else _compact(clause).replace(_compact(subject), "")
        )
        if _VALUE.search(rest):
            if not _supported_fact(clause, content, subject):
                return False
            continue
        if not missing:
            if not re.fullmatch(r"(?:根据|依据|基于)[^为是]{1,24}", clause) and not _supported_fact(
                clause, content, subject
            ):
                return False
            continue
        if re.search(r"\bnot (?:unknown|unspecified|not)\b|并非|不是", clause):
            return False
        if field in clause:
            if not _same_target(clause, subject, field):
                return False
            found = True
    return True if found else None


def missing_quality(case, sample) -> bool | None:
    """Require a cited, scoped gap or a genuine no-evidence refusal."""
    lines = [s.strip() for s in _normalize(sample.answer).splitlines() if s.strip()]
    body = "\n".join(s for s in lines if not _FOOTER.fullmatch(s))
    if not body:
        return False
    if not sample.sources:
        state = (sample.metadata.get("retrieval_diagnostics") or {}).get("state")
        return bool(
            not case.get("manual_required")
            and sample.metadata.get("refused")
            and state in ("empty", "weak")
            and body in _REFUSALS
        )
    target = _target(case.get("query", ""))
    if target is None:
        return None

    required = set(case.get("sources", []))
    cited = set()
    for line in body.splitlines():
        start = 0
        for match in _REFERENCE.finditer(line):
            claim = line[start : match.start()].strip()
            start = match.end()
            source = _resolve(match[1].strip(), sample.sources)
            if not source or not claim or (required and source.get("source") not in required):
                return False
            if not all(
                source.get(k)
                for k in (
                    "source",
                    "document_id",
                    "chunk_id",
                    "file_hash",
                    "original_available",
                    "content",
                )
            ):
                return None
            if not _about(target[0], source):
                return False
            result = _check_claim(claim, target, _normalize(source["content"]))
            if result is False:
                return False
            if result:
                cited.add(source["source"])
        if line[start:].strip(" .。"):
            return False
    return bool(cited) and required <= cited
