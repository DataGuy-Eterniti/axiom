"""EXP-002: Live SIE retrieval smoke test."""

import json
import os
from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone
from importlib.metadata import version

from axiom.sie.adapter import SIEAdapter
from axiom.retrieval.semantic import SemanticRetriever


def main():
    if os.getenv("AXIOM_ALLOW_LIVE_SIE") != "1":
        raise SystemExit(
            "Live inference requires explicit authorization."
        )

    adapter = SIEAdapter()
    retriever = SemanticRetriever(adapter)

    documents = [
        (
            "CASE-A",
            "def divide(a, b): return a / b "
            "# Raises ZeroDivisionError when b is zero"
        ),
        (
            "CASE-B",
            "def greet(name): return 'Hello ' + name"
        ),
        (
            "CASE-C",
            "def sort_values(values): return sorted(values)"
        ),
    ]

    query = "Prevent division by zero in a Python function"

    retriever.index(documents)

    semantic_results = retriever.search(
        query, top_k=3
    )

    reranked = adapter.rerank(
        query,
        [text for _, text in documents],
    )

    report = {
        "experiment_id": "EXP-002",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "dataset_type": "synthetic_smoke_test",
        "sdk_version": version("sie-sdk"),
        "embedding_model": adapter.embedding_model,
        "reranker_model": adapter.reranker_model,
        "query": query,
        "expected_relevant_document": "CASE-A",
        "candidate_order": [
            doc_id for doc_id, _ in documents
        ],
        "embedding_dimension": len(
            retriever.vectors[0]
        ),
        "semantic_ranking": [
            asdict(result)
            for result in semantic_results
        ],
        "reranking": [
            {
                "item_id": entry["item_id"],
                "score": float(entry["score"]),
                "rank": int(entry["rank"]),
            }
            for entry in reranked
        ],
        "metrics": [
            asdict(metric)
            for metric in adapter.metrics
        ],
        "actual_cost_usd": None,
        "cost_status": "pending_console_verification",
    }

    output = Path("results/raw/EXP-002.json")

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))
    print("\nLive inference smoke test completed.")


if __name__ == "__main__":
    main()
