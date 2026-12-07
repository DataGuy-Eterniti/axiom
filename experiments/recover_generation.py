"""EXP-009: Offline recovery of repeated model-generated code."""

import ast
import hashlib
import json
from pathlib import Path
from datetime import datetime, timezone


def recover_repeated_function(raw):

    tree = ast.parse(raw)

    if len(tree.body) < 2:
        raise ValueError("Repeated functions required.")

    if not all(
        isinstance(node, ast.FunctionDef)
        for node in tree.body
    ):
        raise ValueError("Unexpected executable statements.")

    first = tree.body[0]

    reference = ast.dump(
        first,
        include_attributes=False,
    )

    for node in tree.body[1:]:

        if ast.dump(
            node,
            include_attributes=False,
        ) != reference:

            raise ValueError(
                "Generated functions are not identical."
            )

    candidate = ast.get_source_segment(raw, first)

    if not candidate:
        raise ValueError("Cannot recover source.")

    compile(candidate, "<candidate>", "exec")

    return candidate, len(tree.body)


def main():

    source = Path(
        "results/raw/EXP-008_20261206T225125923256Z.json"
    )

    original_bytes = source.read_bytes()

    report = json.loads(
        original_bytes.decode("utf-8-sig")
    )

    generation = report["generation_metrics"][0]

    candidate, repetitions = recover_repeated_function(
        generation["text"]
    )

    expected = report["retrieved_evidence"][0]

    original_tree = ast.parse(expected["text"])
    recovered_tree = ast.parse(candidate)

    original = original_tree.body[0]
    recovered = recovered_tree.body[0]

    if original.name != recovered.name:
        raise ValueError("Function name changed.")

    if ast.dump(original.args) != ast.dump(recovered.args):
        raise ValueError("Function signature changed.")

    if ast.dump(original) == ast.dump(recovered):
        raise ValueError("No effective repair.")

    output = Path("artifacts/EXP-009")
    output.mkdir(parents=True, exist_ok=True)

    candidate_file = output / "candidate.py"

    candidate_file.write_text(
        candidate + "\n",
        encoding="utf-8",
    )

    result = {
        "experiment_id": "EXP-009",
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "mode": "offline_model_output_recovery",
        "source_experiment": source.name,
        "source_report_sha256": hashlib.sha256(
            original_bytes
        ).hexdigest(),
        "generation_model": generation["model"],
        "original_finish_reason": generation["finish_reason"],
        "identical_function_count": repetitions,
        "function_name": recovered.name,
        "signature_preserved": True,
        "syntax_valid": True,
        "candidate_sha256": hashlib.sha256(
            candidate_file.read_bytes()
        ).hexdigest(),
        "new_inference_calls": 0,
        "additional_inference_cost_usd": 0,
        "behavioural_verification": "pending",
        "status": "candidate_recovered",
    }

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    destination = Path(
        f"results/raw/EXP-009_{stamp}.json"
    )

    destination.write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )

    assert source.read_bytes() == original_bytes

    print(json.dumps(result, indent=2))
    print("\n=== RECOVERED MODEL CANDIDATE ===")
    print(candidate)
    print("\nEvidence saved:", destination)


if __name__ == "__main__":
    main()
