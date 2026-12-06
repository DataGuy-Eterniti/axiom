import tempfile
import unittest
from pathlib import Path

from axiom.retrieval.structural import StructuralIndexer
from axiom.retrieval.hybrid import tokens


class StructuralTests(unittest.TestCase):

    def parse(self, source):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "sample.py"
            path.write_text(source, encoding="utf-8")

            return StructuralIndexer().parse_file(
                path, root
            )

    def test_function_detection(self):
        chunks = self.parse(
            "def divide(a, b):\n    return a / b\n"
        )

        self.assertEqual(chunks[0].symbol, "divide")
        self.assertEqual(chunks[0].start_line, 1)
        self.assertEqual(chunks[0].end_line, 2)

    def test_class_method_detection(self):
        chunks = self.parse(
            "class Calculator:\n"
            "    def add(self, a, b):\n"
            "        return a + b\n"
        )

        symbols = [chunk.symbol for chunk in chunks]

        self.assertIn("Calculator", symbols)
        self.assertIn("Calculator.add", symbols)

    def test_async_function_detection(self):
        chunks = self.parse(
            "async def fetch():\n    return 1\n"
        )

        self.assertEqual(
            chunks[0].kind,
            "AsyncFunctionDef",
        )

    def test_module_fallback(self):
        chunks = self.parse("VALUE = 42\n")

        self.assertEqual(
            chunks[0].symbol,
            "<module>",
        )

    def test_decorator_preservation(self):
        chunks = self.parse(
            "@staticmethod\n"
            "def add(a, b):\n"
            "    return a + b\n"
        )

        self.assertEqual(
            chunks[0].start_line, 1
        )

    def test_tokenization(self):
        self.assertEqual(
            tokens("Division division calculate"),
            {"division", "calculate"},
        )


if __name__ == "__main__":
    unittest.main()
