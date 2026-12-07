import json
import unittest

from types import SimpleNamespace
from unittest.mock import Mock

from axiom.agent.evidence_planner import EvidencePlanner


class EvidencePlannerTests(unittest.TestCase):

    def setUp(self):
        self.generator = Mock()
        self.planner = EvidencePlanner(self.generator)

        self.evidence = [{
            "id": "E1",
            "path": "calculator.py",
            "symbol": "double",
            "text": "def double(x):\n    return x + 1",
        }]

    def respond(self, identifier="E1", replacement=None):
        self.generator.generate.return_value = SimpleNamespace(
            text=json.dumps({
                "diagnosis": "Incorrect arithmetic",
                "evidence_id": identifier,
                "replacement": (
                    replacement
                    if replacement is not None
                    else "def double(x):\n    return x * 2"
                ),
                "abstain": False,
            })
        )

    def test_deterministic_anchor_resolution(self):
        self.respond()

        result = self.planner.propose(
            "Double the input.",
            self.evidence,
            ["calculator.py"],
        )

        self.assertEqual(
            result.edits[0].original,
            self.evidence[0]["text"],
        )

        self.assertEqual(
            result.edits[0].path,
            "calculator.py",
        )

    def test_unknown_evidence_rejected(self):
        self.respond(identifier="E999")

        with self.assertRaises(ValueError):
            self.planner.propose(
                "Double the input.",
                self.evidence,
                ["calculator.py"],
            )

    def test_unauthorized_file_rejected(self):
        self.respond()

        with self.assertRaises(ValueError):
            self.planner.propose(
                "Double the input.",
                self.evidence,
                ["other.py"],
            )

    def test_empty_replacement_rejected(self):
        self.respond(replacement="")

        with self.assertRaises(ValueError):
            self.planner.propose(
                "Double the input.",
                self.evidence,
                ["calculator.py"],
            )

    def test_invalid_json_rejected(self):
        self.generator.generate.return_value = SimpleNamespace(
            text="invalid JSON"
        )

        with self.assertRaises(ValueError):
            self.planner.propose(
                "Double the input.",
                self.evidence,
                ["calculator.py"],
            )

    def test_abstention(self):
        self.generator.generate.return_value = SimpleNamespace(
            text=json.dumps({
                "diagnosis": "Insufficient evidence",
                "evidence_id": "",
                "replacement": "",
                "abstain": True,
            })
        )

        result = self.planner.propose(
            "Unknown defect.",
            self.evidence,
            ["calculator.py"],
        )

        self.assertTrue(result.abstain)
        self.assertEqual(len(result.edits), 0)


if __name__ == "__main__":
    unittest.main()
