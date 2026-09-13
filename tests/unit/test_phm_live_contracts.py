from __future__ import annotations

import copy

import pytest

from scripts.phm_system_eval.live_contracts import (
    normalize_series,
    rows_digest,
    validate_binding,
    validate_inference,
)


def series():
    return {
        "code": 200,
        "data": {
            "timestamps": [100, 200, 300],
            "parameters": [{"name": "VIBRATION_MM_S", "values": ["0.25", "11.35", "1"]}],
        },
    }


def test_real_dm_strings_and_uppercase_preserve_ordered_values():
    rows = normalize_series(series(), start=100, end=300, count=3)
    assert rows == [[100, 0.25], [200, 11.35], [300, 1.0]]
    assert rows_digest(rows) != rows_digest(list(reversed(rows)))


@pytest.mark.parametrize("value", [True, "NaN", "Infinity", "", "1 mm/s", None, 2**2048])
def test_numeric_coercion_rejects_invalid_evidence(value):
    response = series()
    response["data"]["parameters"][0]["values"][0] = value
    with pytest.raises(ValueError):
        normalize_series(response, start=100, end=300, count=3)


def test_duplicate_sensor_and_out_of_window_time_are_not_normalized_away():
    response = series()
    response["data"]["parameters"].append(copy.deepcopy(response["data"]["parameters"][0]))
    with pytest.raises(ValueError):
        normalize_series(response, start=100, end=300, count=3)
    response = series()
    response["data"]["timestamps"][0] = 99
    with pytest.raises(ValueError):
        normalize_series(response, start=100, end=300, count=3)


def test_malformed_sensor_name_is_an_evidence_error():
    response = series()
    response["data"]["parameters"][0]["name"] = True
    with pytest.raises(ValueError):
        normalize_series(response, start=100, end=300, count=3)


def test_upload_success_cannot_substitute_real_sortie_and_mapping():
    expected = {
        "aircraft": "SYN-1",
        "flight": "FLIGHT-1",
        "sortie_id": 7,
        "item_id": 9,
        "table": "csv_synthetic_1",
    }
    sortie = {"sortieId": 7, "aircraftNumber": "SYN-1", "sortieNumber": "FLIGHT-1"}
    mapping = {
        "mappingId": 3,
        "sortieId": 7,
        "aircraftNumber": "SYN-1",
        "itemId": 9,
        "csvTableName": "synthetic_1",
    }
    assert validate_binding(expected, sortie, [mapping])
    assert not validate_binding(expected, sortie, [])
    assert not validate_binding(expected, sortie, [mapping, mapping])
    for field, value in (
        ("sortieId", 8),
        ("itemId", 10),
        ("aircraftNumber", "SYN-2"),
        ("csvTableName", "csv_csv_synthetic_1"),
    ):
        wrong = {**mapping, field: value}
        assert not validate_binding(expected, sortie, [wrong])


def test_inference_requires_every_zero_based_position_once():
    result = [{"loss": 0.0, "outputs": [[0.1], [0.2], [0.3]], "ids": [0, 1, 2]}]
    assert validate_inference(result, 3)
    for ids in ([1, 2, 3], [0, 0, 2], [0, 1], [True, 1, 2]):
        assert not validate_inference([{**result[0], "ids": ids}], 3)
    assert not validate_inference([{**result[0], "outputs": [[0.1], [float("nan")], [0.3]]}], 3)
    assert not validate_inference({"state": "LOADED", "result": result}, 3)
