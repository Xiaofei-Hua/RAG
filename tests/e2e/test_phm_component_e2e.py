from __future__ import annotations

from scripts.configure_phm_component import retrieve_evidence


def test_headless_and_built_frontend_have_the_same_api_schema(tmp_path, monkeypatch, client):
    from api.main import create_app

    web_dist = tmp_path / "web-dist"
    monkeypatch.setenv("WEB_DIST_DIR", str(web_dist))
    headless = create_app().openapi()["paths"]
    web_dist.mkdir()
    (web_dist / "index.html").write_text("<html>fixture</html>")
    built = create_app().openapi()["paths"]
    assert headless.keys() == built.keys()
    assert "/api" in headless and "/" not in headless
    assert client.get("/api").status_code == 200


def test_rag_tool_preserves_ambiguous_empty_retrieval(client, monkeypatch):
    from core.retrieval import hybrid_retriever

    class EmptyRetriever:
        async def aretrieve(self, query, top_k):
            return []

    monkeypatch.setattr(hybrid_retriever, "get_hybrid_retriever", lambda: EmptyRetriever())
    result = retrieve_evidence(client, "http://testserver", "known fixture", 3)
    assert result["transport_available"] is True
    assert result["retrieval_status"] == "empty_or_unavailable"
    assert result["score"] is None


def test_component_tool_consumes_live_retrieval_envelope(client, monkeypatch):
    from langchain_core.documents import Document

    from core.retrieval import hybrid_retriever

    class FixtureRetriever:
        async def aretrieve(self, query, top_k):
            return [Document(page_content="fixture evidence", metadata={"source": "fixture.md"})]

    monkeypatch.setattr(hybrid_retriever, "get_hybrid_retriever", lambda: FixtureRetriever())
    assert client.get("/live").json()["status"] == "alive"
    result = retrieve_evidence(client, "http://testserver", "fixture", 2)
    assert result["retrieval_status"] == "evidence_returned"
    assert result["results"][0]["source"] == "fixture.md"
    assert result["results"][0]["retrieval_score"] is None
