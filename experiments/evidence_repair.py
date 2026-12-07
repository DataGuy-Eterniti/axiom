"""EXP-007: Integrated AXIOM live repair demonstration."""

import json
import os
import tempfile
from pathlib import Path
from dataclasses import asdict
from datetime import datetime, timezone

from axiom.agent.orchestrator import RepairOrchestrator
from axiom.agent.evidence_planner import EvidencePlanner
from axiom.agent.evidence_planner import EVIDENCE_REPAIR_SCHEMA
from axiom.retrieval.hybrid import HybridRetriever
from axiom.sie.adapter import SIEAdapter
from axiom.sie.generation import GenerationAdapter
from axiom.verification.behaviour import (
    BehaviourContract,
    BehaviourVerifier,
)
from axiom.verification.sandbox import DockerSandbox


SOURCE = """
def order_total(items):
    total = 0
    for price, quantity in items:
        total += price
    return total


def item_count(items):
    return sum(quantity for _, quantity in items)


def format_total(total):
    return f"${total:.2f}"


def is_empty(items):
    return len(items) == 0
""".lstrip()


ISSUE = (
    "The order_total function calculates the wrong total "
    "when an item has a quantity greater than one. "
    "It must calculate the sum of each item's unit price "
    "multiplied by its quantity. Empty orders must return "
    "zero. Preserve the other functions."
)


def approval(diff, approval_id):
    print("\n=== PROPOSED REPAIR ===\n")
    print(diff)

    print("\nApproval fingerprint:", approval_id)

    answer = input(
        "\nAuthorize isolated verification? [yes/no]: "
    ).strip().lower()

    return approval_id if answer == "yes" else None


def main():
    if os.getenv("AXIOM_ALLOW_LIVE_SIE") != "1":
        raise SystemExit(
            "Live inference requires explicit authorization."
        )

    contract = BehaviourContract(
        case_id="SYNTHETIC-002",
        regression='assert order_total([(10, 3)]) == 30',
        independent="assert order_total([]) == 0\nassert order_total([(10, 0)]) == 0\nassert order_total([(5, 2), (7, 3)]) == 31\nassert order_total([(2.5, 4)]) == 10\nassert item_count([(5, 2), (7, 3)]) == 5\nassert format_total(31) == '$31.00'\nassert is_empty([]) is True\nassert is_empty([(1, 1)]) is False",
    )

    adapter = SIEAdapter()

    generator = GenerationAdapter(
        max_new_tokens=1024,
        grammar={
            "json_schema": EVIDENCE_REPAIR_SCHEMA,
            "label": "axiom_repair",
            "strict": True,
        },
    )

    verifier = BehaviourVerifier(DockerSandbox())

    agent = RepairOrchestrator(
        retriever=HybridRetriever(adapter),
        planner=EvidencePlanner(generator),
        verifier=verifier,
        max_attempts=2,
    )

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output = Path(
        f"results/raw/EXP-007_{stamp}.json"
    )

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)

        target = root / "orders.py"

        target.write_text(
            SOURCE,
            encoding="utf-8",
        )

        try:
            report = agent.run(
                root=root,
                issue=ISSUE,
                allowed_file="orders.py",
                contract=contract,
                approve=approval,
                output=output,
            )

        finally:
            if output.exists():
                report = json.loads(
                    output.read_text(encoding="utf-8")
                )

                report["experiment_id"] = "EXP-007"
                report["dataset_type"] = (
                    "synthetic_evidence_addressed_repair"
                )
                report["retrieval_metrics"] = [
                    asdict(item) for item in adapter.metrics
                ]
                report["generation_model"] = generator.model
                report["generation_call_count"] = len(
                    generator.history
                )
                report["generation_metrics"] = [
                    asdict(item) for item in generator.history
                ]

                report["generation_grammar_enabled"] = (
                    generator.grammar is not None
                )

                report["generation_seed"] = 42
                report["generation_temperature"] = 0.1
                report["actual_cost_usd"] = None

                output.write_text(
                    json.dumps(report, indent=2),
                    encoding="utf-8",
                )

        print("\n=== FINAL AXIOM REPORT ===")
        print(json.dumps(report, indent=2))
        print(f"\nEvidence saved: {output}")

        if report["status"] != "verified":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
