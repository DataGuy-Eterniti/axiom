"""Evidence-constrained, single-module repair orchestration."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from axiom.repair.patch import RepairPreparer, PatchRejected
from axiom.retrieval.structural import StructuralIndexer
from axiom.safety.policy import PolicyGate
from axiom.tools.trace import TraceRecorder


class RepairOrchestrator:

    def __init__(
        self,
        retriever,
        planner,
        verifier,
        max_attempts=3,
    ):
        if not 1 <= max_attempts <= 3:
            raise ValueError("Attempt limit must be 1-3.")

        self.retriever = retriever
        self.planner = planner
        self.verifier = verifier
        self.max_attempts = max_attempts
        self.policy = PolicyGate()

    def run(
        self,
        root,
        issue,
        allowed_file,
        contract,
        approve,
        output,
    ):
        root = Path(root).resolve()
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)

        trace = TraceRecorder(
            output.with_suffix(".jsonl")
        )

        preparer = RepairPreparer(
            root, [allowed_file]
        )

        target = preparer.resolve_target(allowed_file)

        locked_contract = contract.fingerprint()
        original_hash = hashlib.sha256(
            target.read_bytes()
        ).hexdigest()

        report = {
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "case_id": contract.case_id,
            "issue": issue,
            "allowed_file": allowed_file,
            "contract_fingerprint": locked_contract,
            "original_sha256": original_hash,
            "max_attempts": self.max_attempts,
            "attempts": [],
            "status": "running",
        }

        def persist():
            report["source_unchanged"] = (
                hashlib.sha256(
                    target.read_bytes()
                ).hexdigest() == original_hash
            )

            output.write_text(
                json.dumps(report, indent=2),
                encoding="utf-8",
            )

        def authorize(action, approved=False):
            decision = self.policy.authorize(
                action, approved=approved
            )

            trace.record(
                action,
                decision.allowed,
                decision.reason,
            )

            if not decision.allowed:
                raise PermissionError(decision.reason)

        def validate_integrity():
            if contract.fingerprint() != locked_contract:
                raise RuntimeError("Contract changed.")

            current = hashlib.sha256(
                target.read_bytes()
            ).hexdigest()

            if current != original_hash:
                raise RuntimeError("Original source changed.")

        feedback = None

        try:
            authorize("read_file")

            chunks = StructuralIndexer().parse_file(
                target, root
            )

            authorize("retrieve_context")

            ranking = self.retriever.search(
                issue, chunks, top_k=5
            )

            evidence = [
                {
                    **item,
                    "id": f"E{index}",
                }
                for index, item in enumerate(ranking, 1)
            ]

            report["retrieved_evidence"] = evidence

            if not evidence:
                report["status"] = "no_evidence"
                return report

            for number in range(1, self.max_attempts + 1):
                validate_integrity()

                attempt = {
                    "attempt": number,
                    "status": "planning",
                }

                report["attempts"].append(attempt)
                persist()

                try:
                    proposal = self.planner.propose(
                        issue,
                        evidence,
                        [allowed_file],
                        previous_feedback=feedback,
                    )

                    attempt["diagnosis"] = proposal.diagnosis
                    attempt["evidence_ids"] = list(
                        proposal.evidence_ids
                    )

                    if proposal.abstain:
                        attempt["status"] = "abstained"
                        report["status"] = "abstained"
                        return report

                    prepared = preparer.prepare(proposal)

                    if len(prepared.files) != 1:
                        raise PatchRejected(
                            "Single-module repair required."
                        )

                except (ValueError, PatchRejected) as error:
                    attempt["status"] = "proposal_rejected"
                    attempt["reason"] = str(error)

                    feedback = (
                        "Proposal rejected by deterministic "
                        f"validation: {error}"
                    )

                    trace.record(
                        "prepare_patch", False, str(error)
                    )

                    persist()
                    continue

                candidate = prepared.files[0]

                attempt["diff"] = candidate.diff
                attempt["approval_id"] = prepared.approval_id

                trace.record(
                    "prepare_patch", True, "Patch validated"
                )

                authorize("inspect_diff")

                approval_id = hashlib.sha256(
                    (
                        prepared.approval_id
                        + locked_contract
                        + original_hash
                    ).encode("utf-8")
                ).hexdigest()

                attempt["bound_approval_id"] = approval_id

                approved = (
                    approve(
                        candidate.diff,
                        approval_id,
                    ) == approval_id
                )

                attempt["approved"] = approved

                if not approved:
                    trace.record(
                        "run_approved_tests",
                        False,
                        "Human approval denied",
                    )

                    attempt["status"] = "approval_denied"
                    report["status"] = "approval_denied"
                    return report

                validate_integrity()

                authorize(
                    "run_approved_tests",
                    approved=True,
                )

                result = self.verifier.verify(
                    candidate.updated_text,
                    contract,
                    locked_contract,
                )

                attempt["verification"] = result

                validate_integrity()

                if result["accepted"]:
                    attempt["status"] = "verified"

                    report["status"] = "verified"
                    report["verified_patch"] = candidate.diff
                    report["candidate_sha256"] = (
                        candidate.after_sha256
                    )

                    trace.record(
                        "verification",
                        True,
                        "Both verification layers passed",
                    )

                    return report

                attempt["status"] = "verification_failed"

                trace.record(
                    "verification",
                    False,
                    "Behavioural checks not satisfied",
                )

                # Do not disclose independent test contents.
                feedback = (
                    "The proposed repair was not accepted "
                    "by behavioural verification. "
                    "Reconsider the general specification "
                    "and preserve unrelated behaviour."
                )

                persist()

            report["status"] = "attempt_limit_reached"
            return report

        except Exception as error:
            report["status"] = "execution_error"
            report["error_type"] = type(error).__name__
            report["error"] = str(error)
            raise

        finally:
            persist()
