"""EXP-010: Independent verification of recovered model output."""

import ast
import difflib
import hashlib
import json

from pathlib import Path
from datetime import datetime, timezone

from axiom.verification.behaviour import BehaviourContract
from axiom.verification.behaviour import BehaviourVerifier
from axiom.verification.sandbox import DockerSandbox


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def main():

    raw_dir = Path("results/raw")

    source_report_path = (
        raw_dir / "EXP-008_20261206T225125923256Z.json"
    )

    recovery_report_path = (
        raw_dir / "EXP-009_20261207T042852124404Z.json"
    )

    candidate_path = Path("artifacts/EXP-009/candidate.py")

    original_report_bytes = source_report_path.read_bytes()

    original_report = json.loads(
        original_report_bytes.decode("utf-8-sig")
    )

    recovery = json.loads(
        recovery_report_path.read_text(encoding="utf-8-sig")
    )

    candidate_bytes = candidate_path.read_bytes()

    if sha256(original_report_bytes) != recovery["source_report_sha256"]:
        raise PermissionError("Original experiment integrity failure.")

    if sha256(candidate_bytes) != recovery["candidate_sha256"]:
        raise PermissionError("Recovered candidate integrity failure.")

    experiment_source = Path(
        "experiments/direct_repair.py"
    ).read_text(encoding="utf-8-sig")

    tree = ast.parse(experiment_source)

    # Recover literal constants without executing the live experiment.

    constants = {}

    for node in ast.walk(tree):

        if isinstance(node, ast.Assign):

            for target in node.targets:

                if isinstance(target, ast.Name):

                    try:
                        constants[target.id] = ast.literal_eval(node.value)

                    except (ValueError, TypeError, SyntaxError):
                        pass

    def resolve(node):

        if isinstance(node, ast.Name):

            if node.id not in constants:
                raise ValueError(
                    f"Unresolved experiment constant: {node.id}"
                )

            return constants[node.id]

        return ast.literal_eval(node)

    contracts = []

    for node in ast.walk(tree):

        if not isinstance(node, ast.Call):
            continue

        if not isinstance(node.func, ast.Name):
            continue

        if node.func.id != "BehaviourContract":
            continue

        try:

            args = [resolve(arg) for arg in node.args]

            kwargs = {
                kw.arg: resolve(kw.value)
                for kw in node.keywords
                if kw.arg
            }

            contracts.append(
                BehaviourContract(*args, **kwargs)
            )

        except (ValueError, TypeError, SyntaxError):
            continue

    locked_fingerprint = original_report["contract_fingerprint"]

    contract = next(
        (
            item for item in contracts
            if item.fingerprint() == locked_fingerprint
        ),
        None,
    )

    if contract is None:
        raise RuntimeError(
            "Could not reconstruct the original verification contract."
        )

    import textwrap

    # Recover the original SOURCE assignment without
    # executing the experiment or making inference calls.

    source_assignments = [
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name)
            and target.id == "SOURCE"
            for target in node.targets
        )
    ]

    if len(source_assignments) != 1:
        raise RuntimeError("Expected one SOURCE assignment.")

    source_node = source_assignments[0]

    if isinstance(source_node, ast.Constant):
        recovered_source = ast.literal_eval(source_node)

    elif (
        isinstance(source_node, ast.Call)
        and isinstance(source_node.func, ast.Attribute)
        and source_node.func.attr == "lstrip"
        and not source_node.args
        and not source_node.keywords
    ):
        recovered_source = ast.literal_eval(
            source_node.func.value
        ).lstrip()

    else:
        raise RuntimeError(
            "Unsupported SOURCE construction."
        )

    if not isinstance(recovered_source, str):
        raise TypeError("SOURCE must be a string.")

    constants["SOURCE"] = recovered_source

    print("Original SOURCE constant recovered.")
    print("Source characters:", len(recovered_source))

    source_variants = {}

    for name, value in constants.items():

        if not isinstance(value, str):
            continue

        variants = {
            "original": value,
            "strip": value.strip(),
            "lstrip": value.lstrip(),
            "rstrip": value.rstrip(),
            "strip_newline": value.strip() + "\n",
            "rstrip_newline": value.rstrip() + "\n",
            "dedent": textwrap.dedent(value),
            "dedent_strip": textwrap.dedent(value).strip(),
            "dedent_strip_newline":
                textwrap.dedent(value).strip() + "\n",
        }

        for transformation, candidate_source in variants.items():

            normalized = candidate_source.replace(
                "\r\n", "\n"
            )

            for newline_name, formatted in (
                ("unchanged", candidate_source),
                ("LF", normalized),
                ("CRLF", normalized.replace("\n", "\r\n")),
            ):

                digest = sha256(formatted.encode("utf-8"))

                source_variants[digest] = (
                    name,
                    transformation,
                    newline_name,
                    formatted,
                )

    match = source_variants.get(
        original_report["original_sha256"]
    )

    original_source = match[3] if match else None

    print("Source variants evaluated:", len(source_variants))

    if match:
        print("Matched source constant:", match[0])
        print("Formatting transformation:", match[1])
        print("Newline format:", match[2])
        print("Original source fingerprint confirmed.")

    if original_source is None:
        raise RuntimeError(
            "Could not reconstruct fingerprint-matched original source."
        )

    anchor = original_report["retrieved_evidence"][0]["text"]

    if "\r\n" in original_source:
        anchor = anchor.replace(
            "\r\n", "\n"
        ).replace("\n", "\r\n")

    if original_source.count(anchor) != 1:
        raise PermissionError("Original source anchor is not unique.")

    candidate = candidate_bytes.decode("utf-8").rstrip()

    if "\r\n" in original_source:
        candidate = candidate.replace(
            "\r\n", "\n"
        ).replace("\n", "\r\n")

    updated_source = original_source.replace(
        anchor,
        candidate,
        1,
    )

    compile(updated_source, "<candidate>", "exec")

    diff = "".join(
        difflib.unified_diff(
            original_source.splitlines(keepends=True),
            updated_source.splitlines(keepends=True),
            fromfile="original/orders.py",
            tofile="candidate/orders.py",
        )
    )

    approval_id = sha256(
        (
            locked_fingerprint
            + sha256(original_source.encode("utf-8"))
            + sha256(updated_source.encode("utf-8"))
        ).encode("utf-8")
    )

    print("\n=== AXIOM REPAIR REVIEW ===")
    print(diff)

    print("\nContract fingerprint:", locked_fingerprint)
    print("Approval ID:", approval_id)

    approval = input(
        "\nEnter APPROVE to authorize isolated verification: "
    ).strip()

    if approval != "APPROVE":
        print("Verification denied. No candidate executed.")
        raise SystemExit(1)

    verifier = BehaviourVerifier(
        DockerSandbox(timeout_seconds=30)
    )

    print("\n=== VERIFYING ORIGINAL DEFECT ===")

    baseline = verifier.verify(
        original_source,
        contract,
        locked_fingerprint,
    )

    print("\n=== VERIFYING MODEL-GENERATED REPAIR ===")

    repaired = verifier.verify(
        updated_source,
        contract,
        locked_fingerprint,
    )

    source_unchanged = (
        source_report_path.read_bytes()
        == original_report_bytes
        and candidate_path.read_bytes() == candidate_bytes
    )

    accepted = (
        not baseline["accepted"]
        and repaired["accepted"]
        and source_unchanged
    )

    report = {
        "experiment_id": "EXP-010",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "mode": "offline_replay_of_live_model_output",
        "dataset_type": "synthetic_controlled_repair",
        "case_id": contract.case_id,
        "generation_model": recovery["generation_model"],
        "source_experiment": source_report_path.name,
        "recovery_experiment": recovery_report_path.name,
        "contract_fingerprint": locked_fingerprint,
        "approval_id": approval_id,
        "human_approved": True,
        "original_sha256": sha256(original_source.encode("utf-8")),
        "candidate_sha256": sha256(updated_source.encode("utf-8")),
        "candidate_artifact_sha256": sha256(candidate_bytes),
        "baseline": baseline,
        "repaired": repaired,
        "source_unchanged": source_unchanged,
        "diff": diff,
        "new_inference_calls": 0,
        "additional_inference_cost_usd": 0,
        "status": "verified" if accepted else "verification_failed",
    }

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    output = raw_dir / f"EXP-010_{stamp}.json"

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    if accepted:

        artifact_dir = Path("artifacts/EXP-010")
        artifact_dir.mkdir(parents=True, exist_ok=True)

        (artifact_dir / "verified.patch").write_text(
            diff, encoding="utf-8"
        )

        (artifact_dir / "verified_candidate.py").write_text(
            updated_source, encoding="utf-8"
        )

    print("\n=== FINAL EXP-010 REPORT ===")
    print(json.dumps(report, indent=2))
    print("\nEvidence saved:", output)

    raise SystemExit(0 if accepted else 1)


if __name__ == "__main__":
    main()
