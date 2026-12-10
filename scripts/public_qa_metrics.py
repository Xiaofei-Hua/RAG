"""Dataset-specific answer scores and separate document-level evidence metrics.

Answer definitions follow CMRC2018 baseline/cmrc2018_evaluate.py (Cui et al.),
HotpotQA hotpot_evaluate_v1.py (Yang, Qi et al.) and SQuAD evaluate-v2.0.py
(Rajpurkar, Jia et al.). See the dataset README for source links and attribution.
"""

from __future__ import annotations

import re
import string
from collections import Counter

CMRC_PUNCTUATION = set("-:_*^/\\~`+=，。：？！“”；’《》·、「」（）－～『』")


def normalize(text, dataset):
    text = str(text).lower().strip()
    if dataset == "cmrc2018":
        return "".join(c for c in text if c not in CMRC_PUNCTUATION)
    text = "".join(c for c in text if c not in string.punctuation)
    return " ".join(re.sub(r"\b(a|an|the)\b", " ", text).split())


def _cmrc_tokens(text):
    from nltk import word_tokenize

    tokens, pending = [], ""
    for char in str(text).lower().strip():
        if char in CMRC_PUNCTUATION:
            continue
        if "\u4e00" <= char <= "\u9fa5":
            if pending:
                tokens.extend(word_tokenize(pending))
                pending = ""
            tokens.append(char)
        else:
            pending += char
    if pending:
        tokens.extend(word_tokenize(pending))
    return tokens


def _common_run(left, right):
    previous, longest = [0] * (len(right) + 1), 0
    for token in left:
        current = [0] * (len(right) + 1)
        for index, other in enumerate(right):
            if token == other:
                current[index + 1] = previous[index] + 1
                longest = max(longest, current[index + 1])
        previous = current
    return longest


def answer_scores(dataset, answer, references):
    references = references or [""]
    exact, f1, included = [], [], []
    for reference in references:
        prediction, gold = normalize(answer, dataset), normalize(reference, dataset)
        exact.append(float(prediction == gold))
        included.append(
            bool(
                gold
                and (
                    gold in prediction
                    if dataset == "cmrc2018"
                    else re.search(
                        rf"(?<![^\W\u4e00-\u9fff]){re.escape(gold)}(?![^\W\u4e00-\u9fff])",
                        prediction,
                    )
                )
            )
        )
        if dataset == "cmrc2018":
            predicted_tokens, gold_tokens = _cmrc_tokens(answer), _cmrc_tokens(reference)
            common = _common_run(predicted_tokens, gold_tokens)
        else:
            predicted_tokens, gold_tokens = prediction.split(), gold.split()
            common = sum((Counter(predicted_tokens) & Counter(gold_tokens)).values())
        if (
            dataset == "hotpotqa"
            and prediction != gold
            and {prediction, gold} & {"yes", "no", "noanswer"}
        ):
            f1.append(0.0)
        elif dataset == "squad2" and (not predicted_tokens or not gold_tokens):
            f1.append(float(predicted_tokens == gold_tokens))
        else:
            f1.append(2 * common / (len(predicted_tokens) + len(gold_tokens)) if common else 0.0)
    return {
        "em": max(exact),
        "f1": max(f1),
        "answer_included": any(included) if any(references) else None,
    }


def evidence_scores(expected, actual):
    expected, actual = set(expected), set(actual)
    return {
        "recall": len(expected & actual) / len(expected) if expected else None,
        "precision": len(expected & actual) / len(actual) if actual and expected else None,
        "gold_documents": len(expected),
        "returned_documents": len(actual),
    }


def score_response(case, response, generation_sources, *, scope_applied=None):
    metadata = response.get("metadata") or {}
    cost = metadata.get("request_cost") or {}
    operations = cost.get("operations") or {}
    failed = bool(
        response.get("error")
        or metadata.get("degradation_code")
        or cost.get("stopped")
        or any(v.get("denied") or v.get("timed_out") for v in operations.values())
    )
    unavailable_reason = (
        "request_unavailable"
        if failed
        else "scope_not_applied"
        if case.get("allowed_sources") and (not scope_applied or metadata.get("route") != "rag")
        else None
    )
    unavailable = unavailable_reason is not None
    answer = response.get("response", "")
    abstained = metadata.get("refused") is True
    scores = (
        answer_scores(case["dataset"], "" if abstained else answer, case["reference_answers"])
        if not unavailable
        else {"em": None, "f1": None, "answer_included": None}
    )
    return {
        **scores,
        "available": not unavailable,
        "unavailable_reason": unavailable_reason,
        "abstained": abstained if not unavailable else None,
        "expected_abstention": case["unanswerable"],
        "generation_evidence": evidence_scores(case["evidence_sources"], generation_sources),
        "citation": evidence_scores(
            case["evidence_sources"], [s.get("source") for s in response.get("sources", [])]
        ),
        "grounding": (metadata.get("answer_validation") or {}).get("grounding"),
    }
