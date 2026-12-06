"""Deterministic, deny-by-default tool authorization."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PolicyDecision:
    allowed: bool
    reason: str


class PolicyGate:

    READ_ONLY = frozenset({
        "read_file",
        "search_code",
        "inspect_diff",
        "retrieve_context",
    })

    APPROVED_ACTIONS = frozenset({
        "write_workspace_file",
        "apply_workspace_patch",
        "run_approved_tests",
    })

    PROHIBITED = frozenset({
        "delete_repository",
        "modify_protected_tests",
        "modify_contract",
        "read_credentials",
        "remote_push",
        "force_push",
        "modify_shared_branch",
        "unrestricted_shell",
    })

    def authorize(
        self,
        action: str,
        approved: bool = False,
    ) -> PolicyDecision:

        if action in self.PROHIBITED:
            return PolicyDecision(
                False,
                "Action explicitly prohibited",
            )

        if action in self.READ_ONLY:
            return PolicyDecision(
                True,
                "Read-only action permitted",
            )

        if action in self.APPROVED_ACTIONS:
            return PolicyDecision(
                approved,
                "Approved scope" if approved
                else "Human approval required",
            )

        return PolicyDecision(
            False,
            "Unknown action denied by default",
        )
