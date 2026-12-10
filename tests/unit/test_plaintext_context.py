"""Plain text preserves nearby evidence within the existing parent budget."""

import pytest


def pack(text):
    from api.routers.documents import _pack_plaintext_documents

    return _pack_plaintext_documents(text, "person.txt")


def test_title_and_fact_share_a_bounded_parent():
    text = "Elena Vale\n\nElena Vale was born in 1883.\n\nShe wrote regional histories."
    docs = pack(text)
    assert [doc.page_content for doc in docs] == [text]
    assert docs[0].metadata == {"source": "person.txt"}


@pytest.mark.parametrize("tail,expected", [("yz", 1), ("yzq", 2)])
def test_existing_3840_character_boundary(tail, expected):
    docs = pack("x" * 3836 + "\n\n" + tail)
    assert len(docs) == expected
    assert all(len(doc.page_content) <= 3840 for doc in docs)
    assert "\n\n".join(doc.page_content for doc in docs) == "x" * 3836 + "\n\n" + tail


def test_oversize_paragraph_reaches_existing_splitter_without_losing_text():
    paragraphs = ["Earlier fact.", "x" * 3841, "A short fact.", "A later fact."]
    docs = pack("\n\n".join(paragraphs))
    assert [doc.page_content for doc in docs] == [
        paragraphs[0],
        paragraphs[1],
        "\n\n".join(paragraphs[2:]),
    ]
    assert all(doc.metadata == {"source": "person.txt"} for doc in docs)


def test_whitespace_and_empty_input_preserve_original_paragraph_semantics():
    assert pack(" \n\n ") == []
    assert [doc.page_content for doc in pack("  title \n\n \n\n fact  ")] == ["title\n\nfact"]


def test_small_sections_skip_both_optional_splitter_factories(monkeypatch):
    from langchain_core.documents import Document

    from api.routers.documents import _split_documents
    from documents import format_parsers

    allocated = []
    monkeypatch.setattr(
        format_parsers, "get_recursive_splitter_type", lambda: allocated.append("recursive")
    )
    docs = [Document(page_content="独立短记录", metadata={"source": "record.txt"})]
    result = _split_documents(docs)
    assert result == docs and result[0].metadata["parent_id"]
    assert allocated == []
