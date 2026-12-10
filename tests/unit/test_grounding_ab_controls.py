import json
from collections import Counter
from pathlib import Path

from scripts.run_grounding_ab import batch_order, ordered_controls, quality_counts


def test_public_controls_defeat_position_only_judge():
    path = Path(__file__).resolve().parents[1] / "fixtures/grounding_public_controls.json"
    cases = json.loads(path.read_text())["cases"]
    positions = [Counter() for _ in range(4)]
    pairs = Counter()
    false_support = false_reject = 0
    for index, case in enumerate(cases):
        controls, order = ordered_controls(case, index)
        assert sorted(order) == [0, 1, 2, 3]
        truth = [claim["supported"] for claim in controls]
        for position, label in enumerate(truth):
            positions[position][label] += 1
        pairs.update((tuple(truth[:2]), tuple(truth[2:])))
        counts = quality_counts([True, False, True, False], truth)
        false_support += counts["false_support"]
        false_reject += counts["false_reject"]
    assert all(position[True] == position[False] == 4 for position in positions)
    assert set(pairs) == {(True, True), (True, False), (False, True), (False, False)}
    assert false_support == false_reject == 8


def test_all_batch_sizes_rotate_through_measurement_positions():
    positions = {size: Counter() for size in (1, 4, 2)}
    for index in range(8):
        for iteration in range(2):
            for position, size in enumerate(batch_order([1, 4, 2], index, iteration)):
                positions[size][position] += 1
    assert all(set(counts) == {0, 1, 2} for counts in positions.values())
    assert all(max(counts.values()) - min(counts.values()) <= 1 for counts in positions.values())
