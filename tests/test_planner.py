import json
import unittest

from types import SimpleNamespace

from axiom.sie.generation import GenerationAdapter
from axiom.agent.planner import (
    RepairPlanner,
    parse_proposal,
)


def proposal():
    return {
        "diagnosis": "Incorrect condition",
        "evidence_ids": ["E1"],
        "edits": [{
            "path": "module.py",
            "original": "return x < 0",
            "replacement": "return x <= 0",
        }],
        "risks": [],
        "abstain": False,
    }


class FakeClient:

    def generate(self, **kwargs):
        return {
            "model": "mock-generation-model",
            "text": json.dumps(proposal()),
            "finish_reason": "stop",
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 50,
            },
            "ttft_ms": 20.0,
            "tpot_ms": 5.0,
        }


class GenerationTests(unittest.TestCase):

    def test_generation_response(self):
        adapter = GenerationAdapter(
            client=FakeClient(),
            model="mock-model",
        )

        result = adapter.generate("Repair this bug.")

        self.assertTrue(result.text)
        self.assertEqual(
            result.finish_reason, "stop"
        )
        self.assertEqual(
            result.usage["prompt_tokens"], 100
        )

    def test_empty_prompt(self):
        adapter = GenerationAdapter(
            client=FakeClient(),
            model="mock-model",
        )

        with self.assertRaises(ValueError):
            adapter.generate(" ")

    def test_generation_history(self):
        adapter = GenerationAdapter(
            client=FakeClient(),
            model="mock-model",
        )

        adapter.generate("test")

        self.assertEqual(len(adapter.history), 1)


class PlannerTests(unittest.TestCase):

    def parse(self, data):
        return parse_proposal(
            json.dumps(data),
            {"module.py"},
            {"E1"},
        )

    def test_valid_proposal(self):
        result = self.parse(proposal())

        self.assertFalse(result.abstain)
        self.assertEqual(len(result.edits), 1)

    def test_unknown_evidence(self):
        data = proposal()
        data["evidence_ids"] = ["INVENTED"]

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_path_traversal(self):
        data = proposal()
        data["edits"][0]["path"] = "../module.py"

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_unauthorized_file(self):
        data = proposal()
        data["edits"][0]["path"] = "other.py"

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_test_modification_blocked(self):
        data = proposal()
        data["edits"][0]["path"] = "tests/test_bug.py"

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_abstention(self):
        data = proposal()
        data["abstain"] = True
        data["edits"] = []

        result = self.parse(data)

        self.assertTrue(result.abstain)

    def test_false_abstention(self):
        data = proposal()
        data["abstain"] = True

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_unknown_fields(self):
        data = proposal()
        data["command"] = "git push"

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_no_evidence(self):
        data = proposal()
        data["evidence_ids"] = []

        with self.assertRaises(ValueError):
            self.parse(data)

    def test_end_to_end_mock_planning(self):
        generator = GenerationAdapter(
            client=FakeClient(),
            model="mock-model",
        )

        planner = RepairPlanner(generator)

        result = planner.propose(
            issue="Boundary condition fails.",
            evidence=[{
                "id": "E1",
                "path": "module.py",
                "text": "return x < 0",
            }],
            allowed_files={"module.py"},
        )

        self.assertEqual(
            result.edits[0].replacement,
            "return x <= 0",
        )


if __name__ == "__main__":
    unittest.main()
