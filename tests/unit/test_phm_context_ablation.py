from __future__ import annotations

import importlib
import json
import re
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_eval


class SpaceTokenizer:
    def encode(self, text, **kwargs):
        return SimpleNamespace(ids=re.findall(r" x|[\s\S]", text))

    def decode(self, ids):
        return "".join(ids)


def subject():
    return importlib.import_module("scripts.model_capacity.context_ablation")


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    import tokenizers

    monkeypatch.setattr(
        tokenizers, "Tokenizer", SimpleNamespace(from_file=lambda _: SpaceTokenizer())
    )
    tokenizer = tmp_path / "tokenizer.json"
    tokenizer.write_text("sealed tokenizer")
    source = tmp_path / "source"
    focused_eval.prepare(tokenizer, source, profile="p5", lengths=[4096, 8192], seeds=[1101])
    return source, tokenizer


@pytest.mark.parametrize("kind", ["tool_single", "tool_chain"])
def test_neutral_preserves_task_truth_and_exact_token_positions(kind):
    tokenizer = SpaceTokenizer()
    case = focused_eval.create_case(tokenizer, 8192, 1101, kind)
    original = json.loads(json.dumps(case))
    changed = subject().neutralize(case, tokenizer)
    assert case == original
    for key in ("expected", "tool_plan", "base_scenario_sha256", "oracle_canary"):
        assert changed[key] == case[key]
    assert changed["content"].split("\n任务：")[-1] == case["content"].split("\n任务：")[-1]
    assert "PHM档案0:" not in changed["content"]
    assert case["oracle_canary"] not in changed["content"]
    assert len(tokenizer.encode(changed["content"]).ids) == case["content_tokens"]
    for marker in re.findall(r"(?m)^归档说明[0-2]：[^\n]+$", case["content"]):
        before = case["content"][: case["content"].index(marker)]
        after = changed["content"][: changed["content"].index(marker)]
        assert len(tokenizer.encode(before).ids) == len(tokenizer.encode(after).ids)


@pytest.mark.parametrize("mistake", ["non_tool", "duplicate_marker", "missing_task"])
def test_neutral_rejects_unknown_structure(mistake):
    tokenizer = SpaceTokenizer()
    case = focused_eval.create_case(tokenizer, 4096, 1101, "tool_single")
    if mistake == "non_tool":
        case["kind"] = "multi_hop"
    elif mistake == "duplicate_marker":
        case["content"] = case["content"].replace("归档说明1：", "归档说明0：")
    else:
        case["content"] = case["content"].replace("\n任务：", "\n问题：")
    with pytest.raises(ValueError):
        subject().neutralize(case, tokenizer)


@pytest.mark.parametrize("variant", ["original", "neutral"])
def test_derivation_keeps_complete_tool_denominator_and_protocol(corpus, tmp_path, variant):
    source, tokenizer = corpus
    output = tmp_path / variant
    subject().derive(source, output, tokenizer, variant)
    old = json.loads((source / "manifest.json").read_text())
    new = json.loads((output / "manifest.json").read_text())
    assert new["cases"] == len(new["schedule"]) == 4
    assert new["base_scenarios"] == 2
    for key in (
        "options",
        "thinking",
        "effective_policy",
        "tool_schema_sha256",
        "tokenizer_sha256",
    ):
        assert new[key] == old[key]
    for entry in new["schedule"]:
        case = json.loads((output / entry["file"]).read_text())
        assert case["kind"].startswith("tool_")
        if variant == "original":
            assert (output / entry["file"]).read_bytes() == (source / entry["file"]).read_bytes()


@pytest.mark.parametrize("mistake", ["missing", "duplicate", "sha", "tokenizer", "policy"])
def test_derivation_rejects_tampered_or_incomplete_source(corpus, tmp_path, mistake):
    source, tokenizer = corpus
    manifest_path = source / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    tool = next(e for e in manifest["schedule"] if e["id"].startswith("tool_"))
    if mistake == "missing":
        manifest["schedule"].remove(tool)
        manifest["cases"] -= 1
    elif mistake == "duplicate":
        manifest["schedule"].append(tool)
        manifest["cases"] += 1
    elif mistake == "sha":
        path = source / tool["file"]
        path.write_bytes(path.read_bytes() + b" ")
    elif mistake == "tokenizer":
        tokenizer.write_text("changed tokenizer")
    else:
        manifest["effective_policy"] += "changed"
    manifest_path.write_text(json.dumps(manifest))
    output = tmp_path / "rejected"
    with pytest.raises(ValueError):
        subject().derive(source, output, tokenizer, "neutral")
    assert not (output / "manifest.json").exists()


def test_derivation_rejects_unknown_variant_before_writing(corpus, tmp_path):
    source, tokenizer = corpus
    with pytest.raises(ValueError):
        subject().derive(source, tmp_path / "out", tokenizer, "helpful_answers")


@pytest.mark.parametrize("field", ["seeds", "lengths"])
def test_derivation_rejects_duplicate_declared_dimensions(corpus, tmp_path, field):
    source, tokenizer = corpus
    path = source / "manifest.json"
    manifest = json.loads(path.read_text())
    manifest[field].append(manifest[field][0])
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError):
        subject().derive(source, tmp_path / "out", tokenizer, "neutral")


def test_uncalibratable_neutral_background_leaves_no_partial_corpus(corpus, tmp_path, monkeypatch):
    import tokenizers

    class UnreachableTokenizer(SpaceTokenizer):
        def encode(self, text, **kwargs):
            return super().encode(text.replace(" x", ""), **kwargs)

    source, tokenizer_path = corpus
    monkeypatch.setattr(
        tokenizers, "Tokenizer", SimpleNamespace(from_file=lambda _: UnreachableTokenizer())
    )
    output = tmp_path / "unreachable"
    with pytest.raises(ValueError, match="cannot match exact token count"):
        subject().derive(source, output, tokenizer_path, "neutral")
    assert not output.exists()
