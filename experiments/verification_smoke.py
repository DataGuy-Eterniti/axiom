"""EXP-004: Compare regression-only and behavioural verification."""

import json

from pathlib import Path
from datetime import datetime, timezone

from axiom.verification.sandbox import DockerSandbox
from axiom.verification.behaviour import (
    BehaviourContract,
    BehaviourVerifier,
)

def main():
    verifier = BehaviourVerifier(DockerSandbox())

    contract = BehaviourContract(
        case_id="SYNTHETIC-001",
        regression="""
assert abs(percentage(25, 100) - 25) < 1e-9
""",
        independent="""
assert abs(percentage(50, 100) - 50) < 1e-9
assert abs(percentage(0, 100)) < 1e-9
assert abs(percentage(100, 100) - 100) < 1e-9
assert abs(percentage(1, 4) - 25) < 1e-9
assert abs(percentage(1, 3) - 100/3) < 1e-9

for value in range(101):
    result = percentage(value, 100)
    assert 0 <= result <= 100
    assert abs(result - value) < 1e-9
""",
    )

    fingerprint = contract.fingerprint()

    candidates = {
        "original_defect": (
            "def percentage(value, total):\n"
            "    return value / total\n"
        ),
        "hardcoded_repair": (
            "def percentage(value, total):\n"
            "    return 25\n"
        ),
        "general_repair": (
            "def percentage(value, total):\n"
            "    return (value / total) * 100\n"
        ),
    }

    report = {
        "experiment_id": "EXP-004",
        "dataset_type": "synthetic_controlled_experiment",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "execution_image": "python:3.12-alpine",
        "contract_fingerprint": fingerprint,
        "candidates": [],
    }

    for name, source in candidates.items():
        result = verifier.verify(
            source,
            contract,
            fingerprint,
        )

        result["candidate"] = name
        result["candidate_origin"] = "human_defined_control"
        result["baseline_accepted"] = (
            result["regression"]["passed"]
        )

        report["candidates"].append(result)

    path = Path("results/raw/EXP-004.json")
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))

    observed = [
        (
            row["baseline_accepted"],
            row["accepted"],
        )
        for row in report["candidates"]
    ]

    expected = [
        (False, False),
        (True, False),
        (True, True),
    ]

    if observed != expected:
        raise SystemExit(
            "Unexpected outcomes: inspect raw evidence."
        )

    print("EXP-004: Expected outcomes verified.")

if __name__ == "__main__":
    main()
