"""Validate real database bindings and fresh upstream algorithm execution."""

from __future__ import annotations

import hashlib
import json
import math
import re
import time
import uuid


def read_live_json(response, expected_type=None):
    response.raise_for_status()
    if response.headers.get("x-phm-evidence-kind") == "synthetic_contract_replay":
        raise ValueError("live evidence cannot use replay")
    raw = response.json()
    if expected_type is not None and not isinstance(raw, expected_type):
        raise ValueError("unknown live response shape")
    return raw


def _finite(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _number(value):
    if isinstance(value, str):
        value = value.strip()
        if not re.fullmatch(r"[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", value):
            raise ValueError("invalid numeric database value")
        value = float(value)
    if not _finite(value):
        raise ValueError("non-finite or non-numeric evidence")
    return float(value)


def normalize_series(response, *, start, end, count):
    """Normalize only the declared numeric sensor from the original CSV endpoint."""
    if not isinstance(response, dict) or response.get("code") != 200:
        raise ValueError("CSV query unavailable")
    data = response.get("data")
    if not isinstance(data, dict):
        raise ValueError("CSV data unavailable")
    timestamps, columns = data.get("timestamps"), data.get("parameters")
    if not isinstance(timestamps, list) or len(timestamps) != count or not timestamps:
        raise ValueError("unexpected timestamp count")
    if not isinstance(columns, list) or len(columns) != 1:
        raise ValueError("ambiguous sensor columns")
    column = columns[0]
    if (
        not isinstance(column, dict)
        or not isinstance(column.get("name"), str)
        or column["name"].casefold() != "vibration_mm_s"
    ):
        raise ValueError("unexpected sensor")
    values = column.get("values")
    if not isinstance(values, list) or len(values) != count:
        raise ValueError("incomplete sensor values")
    if not all(type(t) is int and start <= t <= end for t in timestamps):
        raise ValueError("timestamp outside the declared window")
    if any(a >= b for a, b in zip(timestamps, timestamps[1:])):
        raise ValueError("unordered or duplicate timestamps")
    return [[timestamp, _number(value)] for timestamp, value in zip(timestamps, values)]


def rows_digest(rows):
    return hashlib.sha256(
        json.dumps(rows, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def validate_binding(expected, sortie, mappings):
    """Require one actual table/item/sortie/aircraft mapping, independently of CSV."""
    if not isinstance(sortie, dict) or not isinstance(mappings, list):
        return False
    if any(
        type(expected[key]) is not int or expected[key] <= 0 for key in ("sortie_id", "item_id")
    ):
        return False
    if (
        type(sortie.get("sortieId")) is not int
        or sortie["sortieId"] != expected["sortie_id"]
        or sortie.get("aircraftNumber") != expected["aircraft"]
        or sortie.get("sortieNumber") != expected["flight"]
    ):
        return False
    table = expected["table"].casefold().removeprefix("csv_")
    selected = [
        row
        for row in mappings
        if isinstance(row, dict)
        and isinstance(row.get("csvTableName"), str)
        and row["csvTableName"].casefold().removeprefix("csv_") == table
    ]
    if len(selected) != 1:
        return False
    row = selected[0]
    return (
        type(row.get("mappingId")) is int
        and row["mappingId"] > 0
        and type(row.get("sortieId")) is int
        and row["sortieId"] == expected["sortie_id"]
        and type(row.get("itemId")) is int
        and row["itemId"] == expected["item_id"]
        and row.get("aircraftNumber") == expected["aircraft"]
    )


def validate_inference(result, count):
    if type(count) is not int or count <= 0 or not isinstance(result, list) or len(result) != 1:
        return False
    row = result[0]
    if not isinstance(row, dict):
        return False
    ids, outputs = row.get("ids"), row.get("outputs")
    if not isinstance(ids, list) or not isinstance(outputs, list):
        return False
    return (
        len(ids) == len(outputs) == count
        and all(type(i) is int for i in ids)
        and set(ids) == set(range(count))
        and _finite(row.get("loss"))
        and all(
            isinstance(values, list) and len(values) == 1 and _finite(values[0])
            for values in outputs
        )
    )


async def fetch_bound_series(client, binding, *, start, end, count, expected_sha256):
    """Read the actual mapping and compare database rows with the frozen fixture."""
    evidence = []

    async def request(method, path, **kwargs):
        response = await client.request(method, path, **kwargs)
        raw = read_live_json(response)
        evidence.append(
            {
                "method": method,
                "url": str(response.request.url),
                "request_sha256": hashlib.sha256(response.request.content).hexdigest(),
                "http_status": response.status_code,
                "response_sha256": hashlib.sha256(response.content).hexdigest(),
                "raw_response": raw,
            }
        )
        return raw

    sortie = await request("GET", f"/api/aircraft/sorties/{binding['sortie_id']}")
    mappings = await request(
        "GET", "/api/aircraft/mappings", params={"sortieId": binding["sortie_id"]}
    )
    if not validate_binding(binding, sortie, mappings):
        raise ValueError("database binding is absent or ambiguous")
    raw = await request(
        "POST",
        "/api/csv/query-timeseries",
        json={
            "tableName": binding["table"],
            "columns": "vibration_mm_s",
            "airplaneNum": binding["aircraft"],
            "flightNum": binding["flight"],
        },
    )
    rows = normalize_series(raw, start=start, end=end, count=count)
    digest = rows_digest(rows)
    if digest != expected_sha256:
        raise ValueError("database readback hash does not match frozen input")
    return {
        "rows": rows,
        "input_rows_sha256": digest,
        "binding_verified": True,
        "http_evidence": evidence,
    }


async def fresh_inference(client, instance, rows, guard):
    """Call the instance directly; a failed request leaves its guard quarantined."""
    if guard.get("quarantined"):
        raise ValueError("algorithm instance quarantined")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", instance):
        raise ValueError("invalid owned instance ID")
    if not rows or len(rows) > 256:
        raise ValueError("current database rows required")
    csv = "timestamp_ms,vibration_mm_s\n" + "".join(f"{t},{v}\n" for t, v in rows)
    body = {
        "dataset": {"content_type": "text_csv", "content": csv, "data_cols": ["vibration_mm_s"]},
        "args": {
            "batch_size": len(rows),
            "device": "cpu",
            "shuffle": False,
            "progress": False,
            "mode": "eval",
        },
        "detach": False,
    }
    started = time.monotonic()
    path = f"/instance/{instance}"
    # 取消、传输失败或响应错误都保留隔离；旧 state 无法解除隔离。
    guard["quarantined"] = True
    before = await client.get(path + "/state/1")
    before_state = read_live_json(before, dict)
    if before_state.get("state") != "LOADED":
        raise ValueError("owned algorithm is not idle")
    response = await client.post(path + "/infer", json=body)
    result = read_live_json(response, list)
    if not validate_inference(result, len(rows)):
        raise ValueError("new inference did not return complete finite results")
    after = await client.get(path + "/state/1")
    state = read_live_json(after, dict)
    if state.get("state") != "LOADED" or state.get("result") != result:
        raise ValueError("new inference state does not match POST result")
    guard["quarantined"] = False
    return {
        "execution_id": uuid.uuid4().hex,
        "fresh_execution_verified": True,
        "input_rows_sha256": rows_digest(rows),
        "request_sha256": hashlib.sha256(response.request.content).hexdigest(),
        "response_sha256": hashlib.sha256(response.content).hexdigest(),
        "post_http_status": response.status_code,
        "result": result,
        "before": before_state,
        "after": state,
        "elapsed_s": time.monotonic() - started,
    }
