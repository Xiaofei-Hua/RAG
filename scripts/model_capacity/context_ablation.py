"""Derive complete paired tool corpora with token-aligned neutral background."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
from pathlib import Path

from scripts.model_capacity.focused_eval import (
    TOOLS,
    count,
    input_budget,
    profile_options,
    profile_policy,
    save,
)

TOOL_KINDS = ("tool_single", "tool_chain")
HEADER = "以下均为合成PHM档案，仅用于测试。\n"


def _fit(tokenizer, prefix, suffix, target):
    repeats = target - count(tokenizer, prefix + suffix)
    for _ in range(8):
        if repeats < 0:
            break
        candidate = prefix + " x" * repeats + suffix
        difference = target - count(tokenizer, candidate)
        if difference == 0:
            return candidate
        repeats += difference
    for nearby in range(max(0, repeats - 4), max(0, repeats + 5)):
        candidate = prefix + " x" * nearby + suffix
        if count(tokenizer, candidate) == target:
            return candidate
    raise ValueError("neutral padding cannot match exact token count")


def neutralize(case, tokenizer):
    """Replace only tool-case background, preserving exact token offsets."""
    content = case["content"]
    records = list(re.finditer(r"(?m)^归档说明([0-2])：[^\n]+$", content))
    if (
        case["kind"] not in TOOL_KINDS
        or not content.startswith(HEADER)
        or content.count("\n任务：") != 1
        or [m.group(1) for m in records] != ["0", "1", "2"]
        or count(tokenizer, content) != case["content_tokens"]
    ):
        raise ValueError("unknown tool case structure")
    task_at = content.index("\n任务：")
    if records[-1].end() >= task_at:
        raise ValueError("archive marker follows task")
    targets = [count(tokenizer, content[: m.start()]) for m in records]
    prefix = HEADER
    for record, target in zip(records, targets):
        prefix = _fit(tokenizer, prefix, "\n", target) + record.group() + "\n"
    changed = _fit(tokenizer, prefix, content[task_at:], case["content_tokens"])
    offsets = [count(tokenizer, changed[: changed.index(m.group())]) for m in records]
    if offsets != targets or count(tokenizer, changed) != case["content_tokens"]:
        raise ValueError("final token alignment changed")
    result = copy.deepcopy(case)
    result.update(
        id=case["id"] + "-neutral-v1",
        content=changed,
        variant="neutral-v1",
        evidence_positions={str(i): n / case["content_tokens"] for i, n in enumerate(offsets)},
    )
    return result


def derive(source, output, tokenizer_path, variant):
    """Freeze all tool cases or reject the entire incomplete derivation."""
    from tokenizers import Tokenizer

    if variant not in ("original", "neutral"):
        raise ValueError("unknown background variant")
    raw_manifest = (source / "manifest.json").read_bytes()
    manifest = json.loads(raw_manifest)
    for field, minimum, maximum in (("seeds", 1, None), ("lengths", 4096, 57344)):
        values = manifest.get(field)
        if (
            not isinstance(values, list)
            or not values
            or any(type(n) is not int or n < minimum or (maximum and n > maximum) for n in values)
            or len(set(values)) != len(values)
        ):
            raise ValueError("invalid source dimensions")
    profile = manifest["profile"]
    policy = profile_policy(profile)
    if (
        manifest.get("schema_version") != 1
        or manifest.get("phase") != "exploration"
        or manifest.get("selection") is not None
        or manifest.get("options") != profile_options(profile)["options"]
        or manifest.get("thinking") is not profile_options(profile)["thinking"]
        or manifest.get("effective_policy") != policy
        or manifest.get("policy_sha256") != hashlib.sha256(policy.encode()).hexdigest()
        or manifest.get("tool_schema_sha256")
        != hashlib.sha256(json.dumps(TOOLS, ensure_ascii=False).encode()).hexdigest()
        or manifest.get("tokenizer_sha256")
        != hashlib.sha256(tokenizer_path.read_bytes()).hexdigest()
        or len(manifest["schedule"]) != manifest["cases"]
    ):
        raise ValueError("source protocol mismatch")
    expected = {
        f"{kind}-s{seed}-t{length}": (kind, seed, length)
        for seed in manifest["seeds"]
        for length in manifest["lengths"]
        for kind in TOOL_KINDS
    }
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    seen, selected, prepared, evidence = set(), set(), [], []
    for entry in manifest["schedule"]:
        if (
            entry["id"] in seen
            or Path(entry["file"]).name != entry["file"]
            or entry["file"] != entry["id"] + ".json"
        ):
            raise ValueError("duplicate or invalid source identity")
        seen.add(entry["id"])
        raw = (source / entry["file"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError("source case changed")
        case = json.loads(raw)
        if case["id"] != entry["id"]:
            raise ValueError("case identity differs from manifest")
        if case["kind"] not in TOOL_KINDS:
            continue
        if expected.get(case["id"]) != (case["kind"], case["seed"], case["target_tokens"]):
            raise ValueError("unexpected source tool case")
        selected.add(case["id"])
        transformed = neutralize(case, tokenizer) if variant == "neutral" else case
        old_budget = input_budget(
            tokenizer,
            {
                "messages": [
                    {"role": "system", "content": policy},
                    {"role": "user", "content": case["content"]},
                ],
                "tools": TOOLS,
            },
        )
        new_budget = input_budget(
            tokenizer,
            {
                "messages": [
                    {"role": "system", "content": policy},
                    {"role": "user", "content": transformed["content"]},
                ],
                "tools": TOOLS,
            },
        )
        if not old_budget["within_budget"] or not new_budget["within_budget"]:
            raise ValueError("derived input exceeds frozen budget")
        if variant == "neutral":
            transformed["initial_input_estimate"] = new_budget["estimated_input"]
            transformed["parent_case_sha256"] = entry["sha256"]
            raw = (json.dumps(transformed, ensure_ascii=False, indent=2) + "\n").encode()
        prepared.append((transformed["id"], raw))
        evidence.append(
            {
                "id": transformed["id"],
                "parent_id": case["id"],
                "parent_case_sha256": entry["sha256"],
                "content_tokens": case["content_tokens"],
                "original_budget": old_budget,
                "derived_budget": new_budget,
                "marker_token_offsets": [
                    count(tokenizer, case["content"][: m.start()])
                    for m in re.finditer(r"(?m)^归档说明[0-2]：", case["content"])
                ],
            }
        )
    if selected != set(expected) or not expected:
        raise ValueError("source tool denominator incomplete")
    output.mkdir(parents=True, exist_ok=False)
    schedule = []
    for ident, raw in prepared:
        path = output / (ident + ".json")
        path.write_bytes(raw)
        schedule.append({"id": ident, "file": path.name, "sha256": hashlib.sha256(raw).hexdigest()})
    save(
        output / "manifest.json",
        {
            **manifest,
            "schedule": schedule,
            "cases": len(schedule),
            "base_scenarios": len(manifest["seeds"]) * len(TOOL_KINDS),
            "ablation": {
                "variant": variant,
                "parent_manifest": str((source / "manifest.json").resolve()),
                "parent_manifest_sha256": hashlib.sha256(raw_manifest).hexdigest(),
                "transform_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "cases": evidence,
            },
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tokenizer", type=Path, required=True)
    parser.add_argument("--variant", choices=["original", "neutral"], required=True)
    args = parser.parse_args()
    derive(args.source, args.output, args.tokenizer, args.variant)


if __name__ == "__main__":
    main()
