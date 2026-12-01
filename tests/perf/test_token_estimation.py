"""Measure the token estimator on the public multilingual evidence corpus."""

import json
from pathlib import Path
from statistics import median
from time import thread_time_ns

import pytest

from core.context.token_budget import estimate_tokens


def _character_estimate(text):
    if not text:
        return 0
    cjk = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    return int(cjk / 1.5 + (len(text) - cjk) / 4) + 1


@pytest.mark.parametrize("workload", ["public", "alternating"])
def test_estimation_preserves_evidence_budgets_and_reduces_cpu_time(workload):
    if workload == "public":
        path = Path(__file__).resolve().parents[2] / "data/benchmark/public_qa/bundle.json"
        documents = json.loads(path.read_text(encoding="utf-8"))["documents"]
        passages = [document["text"] for document in documents.values()]
    else:
        passages = ["a文" * 8000]
    boundaries = [
        "",
        "A",
        "\u4dff" * 12,
        "\u4e00" * 12,
        "\u9fff" * 12,
        "\ua000" * 12,
        "a文𠮷🙂" * 127,
        "\ud800文\udfff",
        "一" * 2047 + "\ud800\udc00\U00020000",
    ]
    for text in passages + boundaries:
        assert estimate_tokens(text) == _character_estimate(text)

    def elapsed(estimate):
        start = thread_time_ns()
        for passage in passages:
            estimate(passage)
        return thread_time_ns() - start

    original, candidate = [], []
    for round_index in range(7):
        if round_index % 2:
            candidate.append(elapsed(estimate_tokens))
            original.append(elapsed(_character_estimate))
        else:
            original.append(elapsed(_character_estimate))
            candidate.append(elapsed(estimate_tokens))
    assert median(candidate) < 0.75 * median(original)


def test_evidence_packing_formats_each_admitted_item_once(monkeypatch):
    import core.retrieval.evidence as module

    evidence = [
        {"content": "端点𠮷🙂" * 17, "title": "图表", "source": f"{i}.md", "metadata": {}}
        for i in range(12)
    ]
    expected = module.render_untrusted_evidence(evidence)
    calls = []
    escape = module._escape_field

    def count_field(value):
        calls.append(value)
        return escape(value)

    monkeypatch.setattr(module, "_escape_field", count_field)
    packed = module.prepare_evidence(evidence, token_budget=estimate_tokens(expected))
    assert packed["context"] == expected
    assert packed["evidence"] == evidence
    assert len(calls) == 2 * len(evidence)
