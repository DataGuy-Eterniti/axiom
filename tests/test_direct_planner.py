import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from axiom.agent.direct_planner import DirectCodePlanner


class DirectPlannerTests(unittest.TestCase):

    def setUp(self):
        self.generator = Mock()
        self.planner = DirectCodePlanner(self.generator)

        self.evidence = [{
            "id": "E1",
            "path": "calc.py",
            "symbol": "double",
            "text": "def double(x):\n    return x + 1",
        }]

    def propose(self, text, finish_reason="stop"):
        self.generator.generate.return_value = (
            SimpleNamespace(
                text=text,
                finish_reason=finish_reason,
            )
        )

        return self.planner.propose(
            "Double the input.",
            self.evidence,
            ["calc.py"],
        )

    def test_valid_repair(self):
        result = self.propose(
            "def double(x):\n    return x * 2"
        )

        self.assertEqual(
            result.edits[0].original,
            self.evidence[0]["text"],
        )

    def test_fenced_python(self):
        result = self.propose(
            "```python\ndef double(x):\n"
            "    return x * 2\n```"
        )
        self.assertEqual(len(result.edits), 1)

    def test_invalid_syntax(self):
        with self.assertRaises(ValueError):
            self.propose("def double(")

    def test_changed_signature(self):
        with self.assertRaises(ValueError):
            self.propose(
                "def double(x, y):\n    return x * 2"
            )

    def test_changed_name(self):
        with self.assertRaises(ValueError):
            self.propose(
                "def triple(x):\n    return x * 3"
            )

    def test_truncated_generation(self):
        with self.assertRaises(ValueError):
            self.propose(
                "def double(x):",
                finish_reason="length",
            )

    def test_additional_function(self):
        with self.assertRaises(ValueError):
            self.propose(
                "def double(x):\n    return x * 2\n"
                "def extra():\n    return 1"
            )

    def test_import_rejected(self):
        with self.assertRaises(ValueError):
            self.propose(
                "def double(x):\n"
                "    import os\n"
                "    return x * 2"
            )

    def test_unchanged_source(self):
        with self.assertRaises(ValueError):
            self.propose(self.evidence[0]["text"])


if __name__ == "__main__":
    unittest.main()
