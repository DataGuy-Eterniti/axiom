"""Lightweight semantic retrieval using SIE embeddings."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class SearchResult:
    document_id: str
    text: str
    similarity: float


def cosine_similarity(a, b):
    if not a or len(a) != len(b):
        raise ValueError("Incompatible vector dimensions")

    dot = sum(x * y for x, y in zip(a, b))

    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))

    if norm_a == 0 or norm_b == 0:
        return 0.0

    return dot / (norm_a * norm_b)


class SemanticRetriever:

    def __init__(self, adapter):
        self.adapter = adapter
        self.documents = []
        self.vectors = []

    def index(self, documents):
        documents = list(documents)

        if not documents:
            raise ValueError("No documents supplied")

        vectors = self.adapter.encode(
            [text for _, text in documents]
        )

        if len(vectors) != len(documents):
            raise RuntimeError("Index size mismatch")

        self.documents = documents
        self.vectors = vectors

    def search(self, query, top_k=5):
        if not self.documents:
            raise RuntimeError("Index has not been initialized")

        query_vector = self.adapter.encode(
            [query],
            is_query=True,
        )[0]

        results = []

        for (doc_id, text), vector in zip(
            self.documents, self.vectors
        ):
            results.append(
                SearchResult(
                    document_id=doc_id,
                    text=text,
                    similarity=cosine_similarity(
                        query_vector, vector
                    ),
                )
            )

        return sorted(
            results,
            key=lambda item: item.similarity,
            reverse=True,
        )[:max(0, top_k)]
