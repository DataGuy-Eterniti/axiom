import json
import tempfile
import unittest

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from axiom.agent.orchestrator import RepairOrchestrator
from axiom.agent.planner import parse_proposal
from axiom.verification.behaviour import BehaviourContract


SOURCE = "def calculate(x):\n    return x + 1\n"


class OrchestratorTests(unittest.TestCase):

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.root = Path(self.directory.name)

        self.target = self.root / "calculator.py"
        self.target.write_text(SOURCE, encoding="utf-8")

        self.output = self.root / "report.json"

        self.contract = BehaviourContract(
            "TEST-001",
            "assert calculate(2) == 4",
            "assert calculate(3) == 6",
        )

        self.retriever = Mock()

        self.retriever.search.return_value = [{
            "path": "calculator.py",
            "symbol": "calculate",
            "text": SOURCE,
        }]

        self.planner = Mock()
        self.verifier = Mock()

        self.verifier.verify.return_value = {
            "accepted": True,
        }

        self.agent = RepairOrchestrator(
            self.retriever,
            self.planner,
            self.verifier,
            max_attempts=2,
        )

    def proposal(self, anchor="return x + 1"):
        return parse_proposal(
            json.dumps({
                "diagnosis": "Incorrect arithmetic operation",
                "evidence_ids": ["E1"],
                "edits": [{
                    "path": "calculator.py",
                    "original": anchor,
                    "replacement": "return x * 2",
                }],
                "risks": [],
                "abstain": False,
            }),
            {"calculator.py"},
            {"E1"},
        )

    def execute(self, approve):
        return self.agent.run(
            root=self.root,
            issue="Calculate twice the input value.",
            allowed_file="calculator.py",
            contract=self.contract,
            approve=approve,
            output=self.output,
        )

    def test_verified_repair(self):
        self.planner.propose.return_value = self.proposal()

        report = self.execute(lambda diff, token: token)

        self.assertEqual(report["status"], "verified")
        self.assertTrue(report["source_unchanged"])
        self.assertEqual(
            self.target.read_text(encoding="utf-8"),
            SOURCE,
        )

        self.verifier.verify.assert_called_once()

    def test_approval_denied(self):
        self.planner.propose.return_value = self.proposal()

        report = self.execute(lambda diff, token: None)

        self.assertEqual(report["status"], "approval_denied")
        self.verifier.verify.assert_not_called()

    def test_invalid_anchor_retry(self):
        self.planner.propose.side_effect = [
            self.proposal("nonexistent anchor"),
            self.proposal(),
        ]

        report = self.execute(lambda diff, token: token)

        self.assertEqual(report["status"], "verified")
        self.assertEqual(len(report["attempts"]), 2)

        self.assertEqual(
            report["attempts"][0]["status"],
            "proposal_rejected",
        )

    def test_attempt_limit(self):
        self.planner.propose.return_value = self.proposal(
            "nonexistent anchor"
        )

        report = self.execute(lambda diff, token: token)

        self.assertEqual(
            report["status"],
            "attempt_limit_reached",
        )

        self.assertEqual(len(report["attempts"]), 2)
        self.verifier.verify.assert_not_called()

    def test_failed_verification_not_accepted(self):
        self.planner.propose.return_value = self.proposal()

        self.verifier.verify.return_value = {
            "accepted": False,
        }

        report = self.execute(lambda diff, token: token)

        self.assertEqual(
            report["status"],
            "attempt_limit_reached",
        )

        self.assertNotIn("verified_patch", report)

    def test_no_evidence(self):
        self.retriever.search.return_value = []

        report = self.execute(lambda diff, token: token)

        self.assertEqual(report["status"], "no_evidence")
        self.planner.propose.assert_not_called()

    def test_report_persisted(self):
        self.planner.propose.return_value = self.proposal()

        self.execute(lambda diff, token: token)

        self.assertTrue(self.output.exists())

        saved = json.loads(
            self.output.read_text(encoding="utf-8")
        )

        self.assertEqual(saved["status"], "verified")

        self.assertTrue(
            self.output.with_suffix(".jsonl").exists()
        )


if __name__ == "__main__":
    unittest.main()
