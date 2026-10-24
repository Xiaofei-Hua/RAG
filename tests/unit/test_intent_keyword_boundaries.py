import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.intent.classifier import IntentClassifier

CASES = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures/english_intent_boundaries.json").read_text()
)


@pytest.mark.parametrize("case", CASES)
def test_english_greeting_boundaries_preserve_real_words(case):
    result = IntentClassifier(SimpleNamespace())._keyword_classify(case["query"])
    assert (result.intent.value if result else None) == case["shortcut"]
