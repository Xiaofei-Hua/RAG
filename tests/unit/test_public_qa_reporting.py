from scripts.run_public_qa import grounding_summary, summarize


def test_unmeasured_strata_keep_planned_denominators():
    report = summarize([], planned_cases=[{"dataset": "squad2", "kind": "unanswerable"}], passes=2)
    assert report["all"]["planned"] == 2
    assert report["squad2/unanswerable"]["unmeasured"] == 2
    assert report["squad2"]["observed"] == 0
    assert report["squad2"]["scored"] == 0
    assert report["squad2"]["em"]["mean"] is None


def test_grounding_totals_keep_partial_and_unreported_answers_distinct():
    rows = [
        {"scores": {"available": True, "grounding": {"total": 2, "judged": 2, "unknown": 0}}},
        {"scores": {"available": False, "grounding": {"total": 4, "judged": 1, "unknown": 3}}},
        {"scores": {"available": True, "grounding": None}},
        {"scores": {"available": False, "grounding": {"total": None, "judged": 0}}},
    ]
    assert grounding_summary(rows) == {
        "reported_answers": 2,
        "unreported_answers": 2,
        "total": 6,
        "judged": 3,
        "unknown": 3,
        "coverage": 0.5,
    }
    absent = grounding_summary(rows[2:])
    assert absent["coverage"] is None
    assert absent["total"] is None
