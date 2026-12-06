import unittest

from axiom.sie.adapter import SIEAdapter
from axiom.retrieval.semantic import (
    cosine_similarity,
    SemanticRetriever,
)


class FakeSIEClient:

    def encode(self, model, items, **kwargs):
        return [
            {"dense": [1.0, 0.0]}
            for _ in items
        ]

    def score(self, model, query, items, **kwargs):
        return {
            "scores": [
                {
                    "item_id": f"item-{i}",
                    "score": float(len(items) - i),
                    "rank": i,
                }
                for i in range(len(items))
            ]
        }


class AdapterTests(unittest.TestCase):

    def setUp(self):
        self.adapter = SIEAdapter(
            client=FakeSIEClient()
        )

    def test_encode(self):
        vectors = self.adapter.encode(["test"])
        self.assertEqual(vectors, [[1.0, 0.0]])

    def test_batch_encoding(self):
        vectors = self.adapter.encode(["a", "b"])
        self.assertEqual(len(vectors), 2)

    def test_empty_encoding(self):
        self.assertEqual(self.adapter.encode([]), [])

    def test_batch_limit(self):
        with self.assertRaises(ValueError):
            self.adapter.encode(["x"] * 33)

    def test_reranking(self):
        scores = self.adapter.rerank(
            "query", ["a", "b"]
        )
        self.assertEqual(len(scores), 2)

    def test_metrics(self):
        self.adapter.encode(["test"])
        self.assertEqual(
            self.adapter.metrics[0].operation,
            "encode",
        )


class RetrievalTests(unittest.TestCase):

    def test_identical_vectors(self):
        self.assertAlmostEqual(
            cosine_similarity([1, 0], [1, 0]), 1
        )

    def test_orthogonal_vectors(self):
        self.assertEqual(
            cosine_similarity([1, 0], [0, 1]), 0
        )

    def test_dimension_mismatch(self):
        with self.assertRaises(ValueError):
            cosine_similarity([1, 0], [1])

    def test_zero_vector(self):
        self.assertEqual(
            cosine_similarity([0, 0], [1, 0]), 0
        )

    def test_index_and_search(self):
        adapter = SIEAdapter(
            client=FakeSIEClient()
        )

        retriever = SemanticRetriever(adapter)

        retriever.index([
            ("file1", "Python function"),
            ("file2", "Python class"),
        ])

        results = retriever.search(
            "Python", top_k=1
        )

        self.assertEqual(len(results), 1)

    def test_uninitialized_index(self):
        retriever = SemanticRetriever(
            SIEAdapter(client=FakeSIEClient())
        )

        with self.assertRaises(RuntimeError):
            retriever.search("query")


if __name__ == "__main__":
    unittest.main()
