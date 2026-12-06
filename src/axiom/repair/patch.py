"""Deterministic, non-executing repair preparation."""

import ast
import difflib
import hashlib
import json
import stat

from pathlib import Path
from dataclasses import dataclass, asdict

from axiom.agent.planner import validate_path


def fingerprint(value):
    return hashlib.sha256(
        value
    ).hexdigest()


@dataclass(frozen=True)
class PreparedFile:
    path: str
    before_sha256: str
    after_sha256: str
    updated_text: str
    diff: str


@dataclass(frozen=True)
class PreparedRepair:
    files: tuple[PreparedFile, ...]
    approval_id: str


class PatchRejected(RuntimeError):
    pass


class RepairPreparer:

    def __init__(self, root, allowed_files):
        self.root = Path(root).resolve(strict=True)

        self.allowed_files = {
            validate_path(path)
            for path in allowed_files
        }

    def resolve_target(self, relative):
        relative = validate_path(relative)

        if relative not in self.allowed_files:
            raise PatchRejected(
                "Target is not authorized."
            )

        target = self.root

        for part in Path(relative).parts:
            target = target / part

            info = target.lstat()

            if target.is_symlink():
                raise PatchRejected(
                    "Symbolic links are prohibited."
                )

            attributes = getattr(
                info,
                "st_file_attributes",
                0,
            )

            if attributes & getattr(
                stat,
                "FILE_ATTRIBUTE_REPARSE_POINT",
                0,
            ):
                raise PatchRejected(
                    "Reparse points are prohibited."
                )

        resolved = target.resolve(strict=True)

        if not resolved.is_relative_to(self.root):
            raise PatchRejected(
                "Target escapes repository."
            )

        if not resolved.is_file():
            raise PatchRejected(
                "Target is not a regular file."
            )

        if resolved.stat().st_nlink > 1:
            raise PatchRejected(
                "Hard-linked file is prohibited."
            )

        return resolved

    def prepare(self, proposal):
        if proposal.abstain:
            raise PatchRejected(
                "Cannot prepare an abstaining proposal."
            )

        if not proposal.edits:
            raise PatchRejected(
                "No proposed edits."
            )

        grouped = {}

        for edit in proposal.edits:
            relative = validate_path(edit.path)

            grouped.setdefault(
                relative, []
            ).append(edit)

        prepared = []

        for relative, edits in sorted(
            grouped.items()
        ):
            target = self.resolve_target(relative)

            raw = target.read_bytes()

            if len(raw) > 2_000_000:
                raise PatchRejected(
                    "Source file exceeds safety limit."
                )

            original = raw.decode("utf-8-sig")

            original = original.replace(
                "\r\n", "\n"
            )

            updated = original

            for edit in edits:
                if not edit.original.strip():
                    raise PatchRejected(
                        "Empty replacement anchor."
                    )

                occurrences = updated.count(
                    edit.original
                )

                if occurrences != 1:
                    raise PatchRejected(
                        f"Expected one matching anchor; "
                        f"found {occurrences}."
                    )

                updated = updated.replace(
                    edit.original,
                    edit.replacement,
                    1,
                )

            if updated == original:
                raise PatchRejected(
                    "Patch makes no effective change."
                )

            try:
                ast.parse(updated)

            except SyntaxError as exc:
                raise PatchRejected(
                    "Generated repair has invalid syntax."
                ) from exc

            diff = "".join(
                difflib.unified_diff(
                    original.splitlines(keepends=True),
                    updated.splitlines(keepends=True),
                    fromfile=f"a/{relative}",
                    tofile=f"b/{relative}",
                )
            )

            prepared.append(
                PreparedFile(
                    path=relative,
                    before_sha256=fingerprint(raw),
                    after_sha256=fingerprint(
                        updated.encode("utf-8")
                    ),
                    updated_text=updated,
                    diff=diff,
                )
            )

        payload = json.dumps(
            [
                asdict(item)
                for item in prepared
            ],
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")

        return PreparedRepair(
            files=tuple(prepared),
            approval_id=fingerprint(payload),
        )
