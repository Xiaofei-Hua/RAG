from core.retrieval.graph_ppr import bounded_shortest_paths, personalized_pagerank


def test_bounded_paths_expand_each_origin_once():
    class Neighbors(dict):
        def __init__(self, neighbors):
            super().__init__(neighbors)
            self.scans = 0

        def __iter__(self):
            self.scans += 1
            return super().__iter__()

    graph = {name: Neighbors({other: 1.0 for other in "abcd" if name != other}) for name in "abcd"}
    assert bounded_shortest_paths(graph, set(graph), max_depth=1, max_paths=4) == [
        ["a", "b"],
        ["a", "c"],
        ["a", "d"],
        ["b", "c"],
    ]
    assert graph["a"].scans == 1


def test_pagerank_reads_weights_once_per_node():
    class Edges(dict):
        def __init__(self, values):
            super().__init__(values)
            self.reads = 0

        def items(self):
            self.reads += 1
            return super().items()

    adjacency = {"a": Edges({"b": 2.0}), "b": Edges({"a": 0.75})}
    result = personalized_pagerank(adjacency, {"a"}, max_iterations=8)
    assert result.iterations == 8
    assert all(edges.reads == 1 for edges in adjacency.values())


def test_mmr_incomplete_embeddings_keep_original_order(monkeypatch):
    from langchain_core.documents import Document

    from core.retrieval import mmr

    class Partial:
        def embed_documents(self, texts):
            return [[1.0, 0.0]]

    docs = [Document(page_content=name) for name in ("red", "blue", "white")]
    monkeypatch.setattr(mmr, "_embeddings", Partial)
    assert mmr.mmr_rerank("q", docs, top_k=2, query_vector=[1, 0]) == docs[:2]
