import unittest

from axiom.verification.sandbox import ExecutionResult
from axiom.verification.behaviour import (
    BehaviourContract,
    BehaviourVerifier,
)

class FakeSandbox:

    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)
        self.calls = 0

    def run_python(self, source):
        self.calls += 1

        outcome = next(self.outcomes)
        marker = source.split("print(")[-1].strip()
        marker = marker[:-1].strip("'\"")

        return ExecutionResult(
            returncode=0 if outcome else 1,
            stdout=marker if outcome else "",
            stderr="" if outcome else "AssertionError",
            elapsed_seconds=0.01,
            timed_out=False,
        )

class VerificationTests(unittest.TestCase):

    def setUp(self):
        self.contract = BehaviourContract(
            "CASE-X",
            "assert f(1) == 1",
            "assert f(2) == 2",
        )

    def test_contract_fingerprint(self):
        self.assertEqual(
            self.contract.fingerprint(),
            self.contract.fingerprint(),
        )

    def test_contract_tampering_blocked(self):
        sandbox = FakeSandbox([True, True])
        verifier = BehaviourVerifier(sandbox)

        with self.assertRaises(PermissionError):
            verifier.verify(
                "def f(x): return x",
                self.contract,
                "invalid-fingerprint",
            )

        self.assertEqual(sandbox.calls, 0)

    def test_both_checks_pass(self):
        verifier = BehaviourVerifier(
            FakeSandbox([True, True])
        )

        result = verifier.verify(
            "def f(x): return x",
            self.contract,
            self.contract.fingerprint(),
        )

        self.assertTrue(result["accepted"])

    def test_hardcoded_repair_rejected(self):
        verifier = BehaviourVerifier(
            FakeSandbox([True, False])
        )

        result = verifier.verify(
            "def f(x): return 1",
            self.contract,
            self.contract.fingerprint(),
        )

        self.assertTrue(result["regression"]["passed"])
        self.assertFalse(result["accepted"])

    def test_regression_failure_rejected(self):
        verifier = BehaviourVerifier(
            FakeSandbox([False, True])
        )

        result = verifier.verify(
            "def f(x): return 2",
            self.contract,
            self.contract.fingerprint(),
        )

        self.assertFalse(result["accepted"])

    def test_empty_contract_rejected(self):
        with self.assertRaises(ValueError):
            BehaviourContract("CASE-X", "", "assert True")

    def test_execution_timeout_not_passed(self):
        result = ExecutionResult(
            0, "", "", 30.0, True
        )

        self.assertFalse(result.passed)

if __name__ == "__main__":
    unittest.main()
