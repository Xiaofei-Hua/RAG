from __future__ import annotations

from types import SimpleNamespace

import pytest

from documents.milvus_db import MilvusManager


def test_equal_score_search_hits_use_stable_chunk_id_order():
    manager = MilvusManager.__new__(MilvusManager)
    manager.config = SimpleNamespace(extra_output_fields=("chunk_id",))
    hits = [
        {
            "id": 2,
            "distance": 0.5,
            "entity": {"text": "second", "source": "s", "title": "", "chunk_id": "b"},
        },
        {
            "id": 1,
            "distance": 0.5,
            "entity": {"text": "first", "source": "s", "title": "", "chunk_id": "a"},
        },
        {
            "id": 3,
            "distance": 0.9,
            "entity": {"text": "best", "source": "s", "title": "", "chunk_id": "z"},
        },
    ]

    converted = manager._convert_search_results([hits])

    assert [result.metadata["chunk_id"] for result in converted] == ["z", "a", "b"]


@pytest.mark.parametrize("field", ["dense", "sparse"])
def test_legacy_search_retries_same_vector_and_filter_with_base_fields(field):
    from unittest.mock import MagicMock

    manager = MilvusManager.__new__(MilvusManager)
    manager.config = SimpleNamespace(
        collection_name="legacy",
        extra_output_fields=("chunk_id",),
        search_params={"nprobe": 4},
        max_retries=1,
        retry_delay=0.01,
        retry_backoff=1,
    )
    manager._client = MagicMock()
    manager._client.search.side_effect = [ValueError("unknown field"), [[]]]
    manager._ensure_collection_loaded = MagicMock()
    manager._assert_collection_compatible = MagicMock()
    scope = 'source == "manual"'
    vector = [0.25, 0.75] if field == "dense" else {3: 0.25}
    search = manager.search_by_vector if field == "dense" else manager.sparse_search

    assert search(vector, top_k=7, filter_expr=scope) == []
    calls = [call.kwargs for call in manager._client.search.call_args_list]
    assert [call.pop("output_fields") for call in calls] == [
        ["text", "source", "title", "chunk_id"],
        ["text", "source", "title"],
    ]
    params = {"metric_type": "IP", "nprobe": 4} if field == "dense" else {"metric_type": "IP"}
    assert (
        calls
        == [
            dict(
                collection_name="legacy",
                data=[vector],
                anns_field=field,
                search_params=params,
                limit=7,
                filter=scope,
            )
        ]
        * 2
    )
