"""EXP-005: Replay and assess the saved live SIE proposal."""

import json
import hashlib
import tempfile

from pathlib import Path
from datetime import datetime, timezone

from axiom.agent.planner import parse_proposal
from axiom.repair.patch import RepairPreparer

def main():
    source = (
        "def percentage(value, total):\n"
        "    return value / total\n"
    )

    prior = Path("results/raw/EXP-003_attempt-02.json")

    data = json.loads(
        prior.read_text(encoding="utf-8-sig")
    )

    raw_response = data["generation"][0]["text"]

    report = {
        "experiment_id": "EXP-005",
        "dataset_type": "synthetic_live_response_replay",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "source_experiment": str(prior),
        "source_sha256": hashlib.sha256(
            prior.read_bytes()
        ).hexdigest(),
        "additional_api_calls": 0,
        "status": "pending",
    }

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        target = root / "calculator.py"

        target.write_text(
            source,
            encoding="utf-8",
        )

        before = target.read_bytes()

        proposal = parse_proposal(
            raw_response,
            {"calculator.py"},
            {"E1", "E2"},
        )

        report["schema_validated"] = True

        preparer = RepairPreparer(
            root,
            {"calculator.py"},
        )

        try:
            preparer.prepare(proposal)
            report["status"] = "unexpected_acceptance"

        except Exception as exc:
            report["status"] = "preparation_rejected"
            report["error_type"] = type(exc).__name__
            report["reason"] = str(exc)

        report["source_unchanged"] = (
            target.read_bytes() == before
        )

        report["anchor_counts"] = [
            {
                "path": edit.path,
                "original": edit.original,
                "occurrences": source.count(edit.original),
            }
            for edit in proposal.edits
        ]

    path = Path("results/raw/EXP-005.json")
    path.parent.mkdir(parents=True, exist_ok=True)

    path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))

    if (
        report["status"] != "preparation_rejected"
        or not report["source_unchanged"]
        or not any(
            row["occurrences"] == 0
            for row in report["anchor_counts"]
        )
    ):
        raise SystemExit("Replay verification failed.")

if __name__ == "__main__":
    main()
