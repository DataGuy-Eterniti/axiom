"""Bounded hybrid engineering retrieval."""

import re
from dataclasses import asdict

from axiom.retrieval.semantic import SemanticRetriever


def tokens(text):
    return set(
        re.findall(
            r"[a-zA-Z_][a-zA-Z_0-9]*",
            text.lower(),
        )
    )


class HybridRetriever:

    def __init__(self, adapter):
        self.adapter = adapter

    def search(self, query, chunks, top_k=5):
        if not 1 <= top_k <= 10:
            raise ValueError("top_k must be between 1 and 10")

        query_terms = tokens(query)

        scored = []

        for chunk in chunks:
            text = (
                f"{chunk.path}\n"
                f"{chunk.symbol}\n"
                f"{chunk.text}"
            )

            overlap = len(
                query_terms & tokens(text)
            )

            scored.append((overlap, chunk, text))

        scored.sort(
            key=lambda item: (
                -item[0],
                item[1].chunk_id,
            )
        )

        candidates = scored[:24]

        if not candidates:
            return []

        retriever = SemanticRetriever(
            self.adapter
        )

        retriever.index([
            (chunk.chunk_id, text)
            for _, chunk, text in candidates
        ])

        semantic = retriever.search(
            query,
            top_k=min(12, len(candidates)),
        )

        reranked = self.adapter.rerank(
            query,
            [item.text for item in semantic],
        )

        chunk_map = {
            chunk.chunk_id: chunk
            for _, chunk, _ in candidates
        }

        results = []
        seen = set()

        for entry in reranked:
            match = re.fullmatch(
                r"item-(\d+)",
                str(entry["item_id"]),
            )

            if match is None:
                raise RuntimeError(
                    "Unexpected reranker item identifier"
                )

            index = int(match.group(1))

            if index >= len(semantic) or index in seen:
                raise RuntimeError(
                    "Invalid or duplicate reranker result"
                )

            seen.add(index)

            original = semantic[index]

            results.append({
                **asdict(
                    chunk_map[original.document_id]
                ),
                "semantic_similarity": (
                    original.similarity
                ),
                "reranker_score": float(
                    entry["score"]
                ),
                "reranker_rank": int(
                    entry["rank"]
                ),
            })

        return sorted(
            results,
            key=lambda item: item["reranker_rank"],
        )[:top_k]
