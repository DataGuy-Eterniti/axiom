"""Verification contract integrity primitives."""

import hashlib
import json
import hmac
from dataclasses import dataclass, asdict


@dataclass(frozen=True)
class VerificationContract:
    case_id: str
    objective: str
    required_checks: tuple[str, ...]
    protected_files: tuple[str, ...]

    def fingerprint(self) -> str:
        payload = json.dumps(
            asdict(self),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

        return hashlib.sha256(payload).hexdigest()

    def verify(self, expected_hash: str) -> bool:
        return hmac.compare_digest(
            self.fingerprint(),
            expected_hash,
        )
