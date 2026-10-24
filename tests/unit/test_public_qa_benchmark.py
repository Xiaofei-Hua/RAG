import pytest

from scripts.prepare_public_qa import build_bundle
from scripts.public_qa_metrics import answer_scores, evidence_scores, score_response


def public_inputs():
    cmrc = [
        {
            "context_id": f"C{i}",
            "title": f"中文文章{i}",
            "context_text": "原始证据" * 400,
            "qas": [{"query_id": f"Q{i}", "query_text": f"问题{i}？", "answers": ["证据"]}],
        }
        for i in range(30)
    ]
    hotpot = [
        {
            "id": f"H{i}",
            "question": f"Question {i}?",
            "answer": "yes",
            "type": "bridge" if i % 2 else "comparison",
            "context": [[f"Title {i}A", ["One. ", "Two. " * 300]], [f"Title {i}B", ["Three."]]],
            "supporting_facts": [[f"Title {i}A", 1], [f"Title {i}B", 0]],
        }
        for i in range(32)
    ]
    squad = {
        "data": [
            {
                "title": f"Article {i}",
                "paragraphs": [
                    {
                        "context": f"Public context {i}.",
                        "qas": [
                            {
                                "id": f"S{i}a",
                                "question": f"Who {i}?",
                                "answers": [{"text": "Public"}],
                                "is_impossible": False,
                            },
                            {
                                "id": f"S{i}n",
                                "question": f"Missing {i}?",
                                "answers": [],
                                "is_impossible": True,
                            },
                        ],
                    }
                ],
            }
            for i in range(25)
        ]
    }
    return cmrc, hotpot, squad


def test_fixed_public_bundle_keeps_official_evidence_and_disjoint_groups():
    bundle = build_bundle(*public_inputs())
    assert bundle == build_bundle(*public_inputs())
    cases = bundle["cases"]
    assert len(cases) == 64
    assert sum(c["split"] == "holdout" for c in cases) == 16
    groups = {
        split: {g for c in cases if c["split"] == split for g in c["groups"]}
        for split in ("development", "holdout")
    }
    assert groups["development"].isdisjoint(groups["holdout"])
    assert any(len(d["text"]) > 1000 for d in bundle["documents"].values())
    for case in cases:
        assert set(case["context_sources"]) <= bundle["documents"].keys()
        if case["dataset"] == "squad2":
            assert case["allowed_sources"] == case["context_sources"]
        if case["dataset"] == "hotpotqa":
            assert case["supporting_facts"][0][1] == 1
            assert len(case["evidence_sources"]) == 2


def test_insufficient_public_groups_cannot_silently_shrink_denominator():
    cmrc, hotpot, squad = public_inputs()
    with pytest.raises(ValueError, match="cmrc"):
        build_bundle(cmrc[:2], hotpot, squad)


def test_metrics_follow_dataset_specific_gold_contracts():
    assert answer_scores("hotpotqa", "yes indeed", ["yes"])["f1"] == 0
    assert answer_scores("hotpotqa", "The Paris!", ["Paris"])["em"] == 1
    assert answer_scores("squad2", "", [""])["f1"] == 1
    assert answer_scores("squad2", "city of Paris", ["London", "Paris"])["f1"] == 0.5
    # 中文官方算法取最长连续共同片段，不取 Counter 交集或非连续子序列。
    assert answer_scores("cmrc2018", "甲乙丁丙", ["甲乙丙"])["f1"] == pytest.approx(4 / 7)
    assert evidence_scores([], [])["recall"] is None
    assert evidence_scores(["a", "b"], ["a", "a", "z"])["recall"] == 0.5


def test_supplemental_inclusion_recognizes_english_answers_in_chinese_prose():
    assert answer_scores(
        "hotpotqa", "根据资料，**My Favorite Martian** 是该电影。", ["My Favorite Martian"]
    )["answer_included"]
    assert answer_scores("squad2", "Paris在法国。", ["Paris"])["answer_included"]
    assert not answer_scores("squad2", "Parisian", ["Paris"])["answer_included"]
    assert not answer_scores("squad2", "éParis", ["Paris"])["answer_included"]


def test_unavailable_is_not_a_correct_abstention():
    case = {
        "dataset": "squad2",
        "reference_answers": [],
        "unanswerable": True,
        "evidence_sources": [],
    }
    response = {
        "response": "资料不足",
        "sources": [],
        "metadata": {"refused": True, "degradation_code": "timeout"},
    }
    assert score_response(case, response, [])["available"] is False
    assert score_response(case, response, [])["em"] is None
    response["metadata"] = {"refused": True}
    score = score_response(case, response, [])
    assert score["em"] == 1
    assert score["citation"]["recall"] is None


def test_cmrc_numeric_reference_uses_official_string_conversion(monkeypatch):
    monkeypatch.setattr("nltk.word_tokenize", str.split)
    # 官方 DEV_171_QUERY_3 同时含字符串和浮点参考答案。
    assert answer_scores("cmrc2018", "7.2", ["7.2", 7.2])["f1"] == 1


def test_missing_detail_in_substantive_answer_is_not_correct_refusal():
    case = {
        "dataset": "squad2",
        "reference_answers": [],
        "unanswerable": True,
        "evidence_sources": [],
    }
    response = {
        "response": "The year is 1999. The document does not mention its author.",
        "metadata": {"refused": False},
    }
    scored = score_response(case, response, [])
    assert scored["em"] == 0
    assert scored["abstained"] is False


def test_scoped_question_that_bypasses_harness_is_unavailable():
    case = {
        "dataset": "squad2",
        "reference_answers": [],
        "unanswerable": True,
        "evidence_sources": [],
        "allowed_sources": ["original.txt"],
    }
    response = {"response": "Cannot determine.", "metadata": {"refused": True, "route": "rag"}}
    missing = score_response(case, response, [], scope_applied=False)
    assert missing["available"] is False
    assert missing["unavailable_reason"] == "scope_not_applied"
    assert missing["em"] is None
    assert score_response(case, response, [], scope_applied=True)["em"] == 1
    response["metadata"]["route"] = "general_chat"
    assert score_response(case, response, [], scope_applied=True)["available"] is False
