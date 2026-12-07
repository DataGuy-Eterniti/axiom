"""Protected regression and behavioural verification."""

import hashlib
import json
import secrets

from dataclasses import dataclass

@dataclass(frozen=True)
class BehaviourContract:
    case_id: str
    regression: str
    independent: str

    def __post_init__(self):
        if not all(
            isinstance(value, str) and value.strip()
            for value in (
                self.case_id,
                self.regression,
                self.independent,
            )
        ):
            raise ValueError("Contract fields cannot be empty.")

    def fingerprint(self):
        payload = json.dumps({
            "case_id": self.case_id,
            "regression": self.regression,
            "independent": self.independent,
        }, sort_keys=True)

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

class BehaviourVerifier:

    def __init__(self, sandbox):
        self.sandbox = sandbox

    def _execute(self, source, checks):
        marker = "AXIOM_PASS_" + secrets.token_hex(16)

        payload = (
            source
            + "\n\n"
            + checks
            + "\nprint("
            + repr(marker)
            + ")\n"
        )

        result = self.sandbox.run_python(payload)

        return {
            "passed": (
                result.passed
                and marker in result.stdout.splitlines()
            ),
            "returncode": result.returncode,
            "stdout": result.stdout.replace(
                marker, "[verification marker]"
            ),
            "stderr": result.stderr,
            "elapsed_seconds": result.elapsed_seconds,
            "timed_out": result.timed_out,
        }

    def verify(self, source, contract, expected_fingerprint):
        if contract.fingerprint() != expected_fingerprint:
            raise PermissionError(
                "Verification contract integrity failure."
            )

        regression = self._execute(
            source, contract.regression
        )

        independent = self._execute(
            source, contract.independent
        )

        if contract.fingerprint() != expected_fingerprint:
            raise PermissionError(
                "Contract changed during verification."
            )

        return {
            "case_id": contract.case_id,
            "contract_fingerprint": expected_fingerprint,
            "regression": regression,
            "independent": independent,
            "accepted": (
                regression["passed"]
                and independent["passed"]
            ),
        }
