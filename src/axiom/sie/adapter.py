"""Superlinked Serverless inference adapter."""

import os
import math
import time
from dataclasses import dataclass

from sie_sdk import SIEClient
from sie_sdk.types import Item


@dataclass(frozen=True)
class InferenceMetrics:
    operation: str
    model: str
    elapsed_seconds: float
    item_count: int


class SIEAdapter:

    def __init__(self, client=None):
        self.embedding_model = os.getenv(
            "SIE_EMBEDDING_MODEL",
            "BAAI/bge-m3",
        )

        self.reranker_model = os.getenv(
            "SIE_RERANKER_MODEL",
            "Qwen/Qwen3-Reranker-0.6B",
        )

        self.metrics = []

        if client is not None:
            self.client = client
        else:
            key = os.getenv("SIE_API_KEY")

            if not key:
                raise RuntimeError(
                    "SIE_API_KEY is not configured"
                )

            self.client = SIEClient(
                base_url="https://api.superlinked.com",
                api_key=key,
                timeout_s=120,
            )

    def encode(self, texts, is_query=False):
        if not texts:
            return []

        if len(texts) > 32:
            raise ValueError("Maximum batch size is 32")

        if any(len(text) > 8000 for text in texts):
            raise ValueError("Input exceeds local size limit")

        started = time.perf_counter()

        response = self.client.encode(
            self.embedding_model,
            [Item(text=text) for text in texts],
            output_types=["dense"],
            is_query=is_query,
            provision_timeout_s=120,
        )

        vectors = [
            [float(value) for value in item["dense"]]
            for item in response
        ]

        if len(vectors) != len(texts):
            raise RuntimeError("Unexpected embedding count")

        if any(
            not vector
            or not all(math.isfinite(v) for v in vector)
            for vector in vectors
        ):
            raise RuntimeError("Invalid embedding response")

        if len({len(vector) for vector in vectors}) != 1:
            raise RuntimeError("Inconsistent vector dimensions")

        self.metrics.append(
            InferenceMetrics(
                operation="encode",
                model=self.embedding_model,
                elapsed_seconds=time.perf_counter() - started,
                item_count=len(texts),
            )
        )

        return vectors

    def rerank(self, query, documents):
        if not documents:
            return []

        if len(documents) > 32:
            raise ValueError("Maximum reranking batch is 32")

        if len(query) > 4000 or any(
            len(text) > 8000 for text in documents
        ):
            raise ValueError("Input exceeds local size limit")

        started = time.perf_counter()

        response = self.client.score(
            self.reranker_model,
            query=Item(text=query),
            items=[Item(text=text) for text in documents],
            provision_timeout_s=120,
        )

        scores = list(response["scores"])

        self.metrics.append(
            InferenceMetrics(
                operation="rerank",
                model=self.reranker_model,
                elapsed_seconds=time.perf_counter() - started,
                item_count=len(documents),
            )
        )

        return scores
