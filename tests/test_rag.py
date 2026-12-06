from src.rag.embeddings import embed_texts, embedding_backend
from src.rag.retriever import retrieve


def test_embeddings_produce_vectors():
    vecs = embed_texts(["data science python statistics"])
    assert len(vecs) == 1
    assert len(vecs[0]) > 10


def test_retrieve_returns_grounded_or_fallback():
    hits = retrieve("transition to data science python statistics machine learning", n_results=5)
    assert isinstance(hits, list)
    # May be empty only if both chroma and keyword miss — keyword should hit courses
    assert len(hits) >= 1
    backend = embedding_backend()
    assert backend in {"sentence-transformers", "hash-fallback"}
