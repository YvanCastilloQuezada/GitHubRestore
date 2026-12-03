from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
from dataclasses import asdict, dataclass
from pathlib import Path


class GitProvenanceError(ValueError):
    """Git provenance could not be established or validated."""


@dataclass(frozen=True)
class RepositoryIdentity:
    schema: str
    common_dir: str
    object_format: str
    identity_sha256: str

    def evidence(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class CommitProvenance:
    repository_identity: str
    commit: str
    parents: tuple[str, ...]

    def evidence(self) -> dict:
        result = asdict(self)
        result["parents"] = list(self.parents)
        return result


class GitProvenanceValidator:
    """Read-only authority for Git repository identity and commit ancestry."""

    SCHEMA = "ARE_GIT_REPOSITORY_IDENTITY_0.1"
    _OBJECT_FORMATS = {
        "sha1": 40,
        "sha256": 64,
    }

    def __init__(self, repository: str | Path, timeout: int = 30):
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
        ):
            raise GitProvenanceError("Invalid Git command timeout")

        try:
            timeout_is_finite = math.isfinite(timeout)
        except (OverflowError, TypeError, ValueError):
            timeout_is_finite = False

        if not timeout_is_finite or timeout <= 0:
            raise GitProvenanceError("Invalid Git command timeout")

        self.repository = Path(repository).expanduser().resolve()
        self.timeout = float(timeout)
        self._git_env = os.environ.copy()
        self._git_env["GIT_NO_REPLACE_OBJECTS"] = "1"

        if not self.repository.exists():
            raise GitProvenanceError("Repository path does not exist")

        self._identity = self._read_identity()

    def _run(self, *args: str) -> str:
        try:
            process = subprocess.run(
                ["git", "-C", str(self.repository), *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self.timeout,
                check=False,
                env=self._git_env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitProvenanceError(str(exc)) from exc

        if process.returncode != 0:
            message = process.stderr.decode("utf-8", "replace").strip()
            raise GitProvenanceError(message or "Git command failed")

        try:
            return process.stdout.decode("utf-8", "strict").strip()
        except UnicodeDecodeError as exc:
            raise GitProvenanceError("Git returned non-UTF-8 output") from exc

    def _read_identity(self) -> RepositoryIdentity:
        shallow = self._run("rev-parse", "--is-shallow-repository")
        if shallow == "true":
            raise GitProvenanceError(
                "Shallow repositories cannot establish complete Git provenance"
            )

        replacement_refs = self._run(
            "for-each-ref",
            "--format=%(refname)",
            "refs/replace",
        )
        if replacement_refs:
            raise GitProvenanceError(
                "Git replace refs are not allowed for provenance validation"
            )

        common_dir = self._run(
            "rev-parse", "--path-format=absolute", "--git-common-dir"
        )
        object_format = self._run("rev-parse", "--show-object-format")

        if object_format not in self._OBJECT_FORMATS:
            raise GitProvenanceError("Unsupported Git object format")

        common_path = Path(common_dir).resolve()
        if not common_path.exists() or not common_path.is_dir():
            raise GitProvenanceError("Git common directory is invalid")

        identity_payload = {
            "schema": self.SCHEMA,
            "common_dir": str(common_path),
            "object_format": object_format,
        }
        canonical = json.dumps(
            identity_payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")

        return RepositoryIdentity(
            schema=self.SCHEMA,
            common_dir=str(common_path),
            object_format=object_format,
            identity_sha256=hashlib.sha256(canonical).hexdigest(),
        )

    @property
    def identity(self) -> RepositoryIdentity:
        return self._identity

    def resolve_commit(self, revision: str) -> str:
        if not isinstance(revision, str) or not revision or revision.startswith("-"):
            raise GitProvenanceError("Invalid commit revision")

        resolved = self._run(
            "rev-parse",
            "--verify",
            "--end-of-options",
            revision + "^{commit}",
        )
        expected_length = self._OBJECT_FORMATS[self.identity.object_format]

        if (
            len(resolved) != expected_length
            or re.fullmatch(r"[0-9a-f]+", resolved) is None
        ):
            raise GitProvenanceError("Invalid resolved commit object ID")

        return resolved

    def inspect_commit(self, revision: str) -> CommitProvenance:
        commit = self.resolve_commit(revision)
        record = self._run("rev-list", "--parents", "-n", "1", commit)
        fields = record.split()

        if not fields or fields[0] != commit:
            raise GitProvenanceError("Git returned an inconsistent commit record")

        parents = tuple(fields[1:])
        expected_length = self._OBJECT_FORMATS[self.identity.object_format]

        for parent in parents:
            if (
                len(parent) != expected_length
                or re.fullmatch(r"[0-9a-f]+", parent) is None
            ):
                raise GitProvenanceError("Invalid parent commit object ID")

        return CommitProvenance(
            repository_identity=self.identity.identity_sha256,
            commit=commit,
            parents=parents,
        )

    def is_ancestor(self, ancestor: str, descendant: str) -> bool:
        ancestor_commit = self.resolve_commit(ancestor)
        descendant_commit = self.resolve_commit(descendant)

        if ancestor_commit == descendant_commit:
            return False

        try:
            process = subprocess.run(
                [
                    "git", "-C", str(self.repository),
                    "merge-base", "--is-ancestor",
                    ancestor_commit, descendant_commit,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=self.timeout,
                check=False,
                env=self._git_env,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitProvenanceError(str(exc)) from exc

        if process.returncode == 0:
            return True
        if process.returncode == 1:
            return False

        message = process.stderr.decode("utf-8", "replace").strip()
        raise GitProvenanceError(message or "Git ancestry check failed")

    def validate_sequence(self, revisions: list[str]) -> dict:
        if not isinstance(revisions, list) or len(revisions) < 2:
            raise GitProvenanceError("A sequence requires at least two commits")

        commits = [self.inspect_commit(item) for item in revisions]
        resolved = [item.commit for item in commits]

        if len(resolved) != len(set(resolved)):
            raise GitProvenanceError("Duplicate commits are not allowed")

        for item in commits:
            if item.repository_identity != self.identity.identity_sha256:
                raise GitProvenanceError("Repository identity mismatch")

        checks = []
        for index in range(len(resolved) - 1):
            ancestor = resolved[index]
            descendant = resolved[index + 1]
            accepted = self.is_ancestor(ancestor, descendant)
            checks.append({
                "ancestor": ancestor,
                "descendant": descendant,
                "is_ancestor": accepted,
            })
            if not accepted:
                raise GitProvenanceError(
                    "Commit sequence is not strictly ancestral: "
                    + ancestor + " -> " + descendant
                )

        return {
            "schema": "ARE_GIT_COMMIT_SEQUENCE_EVIDENCE_0.1",
            "repository_identity": self.identity.identity_sha256,
            "commits": [item.evidence() for item in commits],
            "ancestry_checks": checks,
            "status": "VALIDATED",
            "production_readiness": "NO_GREEN",
        }
