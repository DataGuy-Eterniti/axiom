import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from axiom.contracts.vault import VerificationContract
from axiom.safety.policy import PolicyGate
from axiom.tools.trace import TraceRecorder


class ContractTests(unittest.TestCase):

    def setUp(self):
        self.contract = VerificationContract(
            case_id="AXIOM-001",
            objective="Repair incorrect behaviour",
            required_checks=("regression", "boundary"),
            protected_files=("tests/test_original.py",),
        )

    def test_valid_contract(self):
        fingerprint = self.contract.fingerprint()
        self.assertTrue(
            self.contract.verify(fingerprint)
        )

    def test_changed_objective_detected(self):
        modified = replace(
            self.contract,
            objective="Accept incorrect behaviour",
        )

        self.assertFalse(
            modified.verify(
                self.contract.fingerprint()
            )
        )

    def test_removed_check_detected(self):
        modified = replace(
            self.contract,
            required_checks=("regression",),
        )

        self.assertFalse(
            modified.verify(
                self.contract.fingerprint()
            )
        )

    def test_deterministic_fingerprint(self):
        self.assertEqual(
            self.contract.fingerprint(),
            self.contract.fingerprint(),
        )


class PolicyTests(unittest.TestCase):

    def setUp(self):
        self.gate = PolicyGate()

    def test_read_allowed(self):
        self.assertTrue(
            self.gate.authorize("read_file").allowed
        )

    def test_preapproval_write_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "write_workspace_file"
            ).allowed
        )

    def test_approved_write_allowed(self):
        self.assertTrue(
            self.gate.authorize(
                "write_workspace_file",
                approved=True,
            ).allowed
        )

    def test_protected_test_change_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "modify_protected_tests",
                approved=True,
            ).allowed
        )

    def test_force_push_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "force_push", approved=True
            ).allowed
        )

    def test_credential_access_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "read_credentials"
            ).allowed
        )

    def test_unknown_action_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "unknown_tool"
            ).allowed
        )

    def test_destructive_action_blocked(self):
        self.assertFalse(
            self.gate.authorize(
                "delete_repository",
                approved=True,
            ).allowed
        )


class TraceTests(unittest.TestCase):

    def test_event_persisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            recorder = TraceRecorder(path)

            event = recorder.record(
                "read_file", True, "completed"
            )

            saved = json.loads(
                path.read_text(encoding="utf-8")
            )

            self.assertEqual(saved, event)

    def test_blocked_action_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            recorder = TraceRecorder(path)

            event = recorder.record(
                "force_push", False, "blocked"
            )

            self.assertFalse(event["allowed"])

    def test_multiple_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "trace.jsonl"
            recorder = TraceRecorder(path)

            recorder.record(
                "read_file", True, "completed"
            )

            recorder.record(
                "force_push", False, "blocked"
            )

            lines = path.read_text(
                encoding="utf-8"
            ).splitlines()

            self.assertEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()
