"""EXP-003: Live SIE repair reasoning smoke test."""

import json
import os

from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone

from axiom.sie.generation import GenerationAdapter
from axiom.agent.planner import RepairPlanner
from axiom.agent.schema import REPAIR_SCHEMA


def main():
    if os.getenv("AXIOM_ALLOW_LIVE_SIE") != "1":
        raise PermissionError(
            "Live inference has not been authorized."
        )

    adapter = GenerationAdapter(
        max_new_tokens=2048,
        grammar={
            "json_schema": REPAIR_SCHEMA,
            "label": "axiom_repair",
            "strict": True,
        },
    )

    planner = RepairPlanner(adapter)

    evidence = [
        {
            "id": "E1",
            "path": "calculator.py",
            "text": (
                "def percentage(value, total):\n"
                "    return value / total\n"
            ),
        },
        {
            "id": "E2",
            "path": "README.md",
            "text": (
                "percentage(value, total) returns "
                "a percentage between 0 and 100 "
                "for valid nonnegative inputs where "
                "value is no greater than total."
            ),
        },
    ]

    report = {
        "experiment_id": "EXP-003",
        "dataset_type": "synthetic_smoke_test",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "model": adapter.model,
        "status": "pending",
        "attempt": 2,
        "structured_generation": True,
        "actual_cost_usd": None,
    }

    try:
        proposal = planner.propose(
            issue=(
                "percentage(25, 100) returns 0.25 "
                "instead of 25. Correct the scaling "
                "without changing valid input behavior."
            ),
            evidence=evidence,
            allowed_files={"calculator.py"},
        )

        report["proposal"] = asdict(proposal)

        report["status"] = (
            "abstained" if proposal.abstain
            else "proposal_validated"
        )

    except Exception as exc:
        report["status"] = "failed"
        report["error_type"] = type(exc).__name__

    finally:
        report["generation"] = [
            asdict(item)
            for item in adapter.history
        ]

        path = Path("results/raw/EXP-003_attempt-02.json")

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        path.write_text(
            json.dumps(report, indent=2),
            encoding="utf-8",
        )

        print(json.dumps(report, indent=2))

    if report["status"] == "failed":
        raise SystemExit(
            "Generation experiment failed."
        )


if __name__ == "__main__":
    main()
