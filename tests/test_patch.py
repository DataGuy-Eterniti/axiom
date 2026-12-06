import tempfile
import unittest

from pathlib import Path

from axiom.agent.planner import (
    CodeEdit,
    RepairProposal,
)

from axiom.repair.patch import (
    RepairPreparer,
    PatchRejected,
)


class PatchTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

        self.file = self.root / "calculator.py"

        self.file.write_text(
            "def percentage(value, total):\n"
            "    return value / total\n",
            encoding="utf-8",
        )

        self.preparer = RepairPreparer(
            self.root,
            {"calculator.py"},
        )

    def tearDown(self):
        self.temp.cleanup()

    def proposal(
        self,
        original="return value / total",
        replacement="return 100 * value / total",
        path="calculator.py",
        abstain=False,
    ):
        return RepairProposal(
            diagnosis="Incorrect scaling",
            evidence_ids=("E1",),
            edits=(
                CodeEdit(
                    path,
                    original,
                    replacement,
                ),
            ),
            risks=(),
            abstain=abstain,
        )

    def test_valid_patch(self):
        result = self.preparer.prepare(
            self.proposal()
        )

        self.assertEqual(len(result.files), 1)

        self.assertIn(
            "+    return 100 * value / total",
            result.files[0].diff,
        )

    def test_original_file_unchanged(self):
        before = self.file.read_bytes()

        self.preparer.prepare(
            self.proposal()
        )

        self.assertEqual(
            self.file.read_bytes(),
            before,
        )

    def test_approval_fingerprint(self):
        a = self.preparer.prepare(
            self.proposal()
        )

        b = self.preparer.prepare(
            self.proposal()
        )

        self.assertEqual(
            a.approval_id,
            b.approval_id,
        )

    def test_changed_patch_fingerprint(self):
        a = self.preparer.prepare(
            self.proposal()
        )

        b = self.preparer.prepare(
            self.proposal(
                replacement="return value / total * 100"
            )
        )

        self.assertNotEqual(
            a.approval_id,
            b.approval_id,
        )

    def test_missing_anchor(self):
        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(
                    original="return nonexistent"
                )
            )

    def test_duplicate_anchor(self):
        self.file.write_text(
            "def a():\n"
            "    return 1\n"
            "def b():\n"
            "    return 1\n",
            encoding="utf-8",
        )

        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(
                    original="return 1",
                    replacement="return 2",
                )
            )

    def test_invalid_syntax(self):
        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(
                    replacement="return ("
                )
            )

    def test_unauthorized_path(self):
        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(path="other.py")
            )

    def test_traversal(self):
        with self.assertRaises(ValueError):
            self.preparer.prepare(
                self.proposal(
                    path="../calculator.py"
                )
            )

    def test_abstention_rejected(self):
        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(abstain=True)
            )

    def test_no_effective_change(self):
        with self.assertRaises(PatchRejected):
            self.preparer.prepare(
                self.proposal(
                    replacement="return value / total"
                )
            )


if __name__ == "__main__":
    unittest.main()
