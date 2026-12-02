import os
import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import analyze_typescript_project


COMPILER = os.environ.get(
    "ARE_TYPESCRIPT_PATH",
    "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript",
)

pytestmark = pytest.mark.skipif(
    not Path(COMPILER).exists(),
    reason="TypeScript compiler unavailable",
)


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ).stdout.strip()


def commit(repo, message):
    git(repo, "add", ".")
    git(repo, "commit", "-m", message)
    return git(repo, "rev-parse", "HEAD")


def analyze(repo, revision, paths):
    reader = GitObjectReader(repo)
    result = analyze_typescript_project(
        reader,
        revision,
        paths,
        COMPILER,
    )
    return {
        symbol["name"]: symbol
        for file in result["files"]
        for symbol in file["symbols"]
    }


@pytest.fixture
def fingerprint_repo(tmp_path):
    repo = tmp_path / "fingerprints"
    repo.mkdir()

    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE Test")

    (repo / "kernel.ts").write_text(
        "export function build(value: number) { return value + 1; }\n",
        encoding="utf-8",
    )

    first = commit(repo, "fingerprint baseline")

    return repo, first


def test_formatting_and_comments_do_not_change_fingerprint(
    fingerprint_repo,
):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        """
// Documentation added later.
export function build(
    value: number
) {
    /* Internal comment */
    return value + 1;
}
""",
        encoding="utf-8",
    )

    second = commit(repo, "format and comments")
    after = analyze(repo, second, ["kernel.ts"])["build"]

    assert (
        before["declaration_fingerprint"]
        == after["declaration_fingerprint"]
    )
    assert (
        before["declaration_shape_fingerprint"]
        == after["declaration_shape_fingerprint"]
    )
    assert (
        before["declaration_rename_fingerprint"]
        == after["declaration_rename_fingerprint"]
    )


def test_renaming_preserves_shape_but_changes_content(
    fingerprint_repo,
):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        "export function construct(input: number) { return input + 1; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "rename declaration and parameter")
    after = analyze(repo, second, ["kernel.ts"])["construct"]

    assert (
        before["declaration_shape_fingerprint"]
        == after["declaration_shape_fingerprint"]
    )
    assert (
        before["declaration_fingerprint"]
        != after["declaration_fingerprint"]
    )


def test_body_change_changes_content_fingerprint(
    fingerprint_repo,
):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        "export function build(value: number) { return value + 2; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "change function body")
    after = analyze(repo, second, ["kernel.ts"])["build"]

    assert (
        before["declaration_fingerprint"]
        != after["declaration_fingerprint"]
    )

    # Numeric literal values are intentionally abstracted in the shape.
    assert (
        before["declaration_shape_fingerprint"]
        == after["declaration_shape_fingerprint"]
    )


def test_structurally_identical_declarations_are_not_same_identity(
    fingerprint_repo,
):
    repo, first = fingerprint_repo

    (repo / "other.ts").write_text(
        "export function assemble(item: number) { return item + 1; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "add structurally similar declaration")

    symbols = analyze(
        repo,
        second,
        ["kernel.ts", "other.ts"],
    )

    build = symbols["build"]
    assemble = symbols["assemble"]

    assert (
        build["declaration_shape_fingerprint"]
        == assemble["declaration_shape_fingerprint"]
    )
    assert build["declaration_id"] != assemble["declaration_id"]


def test_fingerprints_are_sha256(fingerprint_repo):
    repo, revision = fingerprint_repo
    symbol = analyze(repo, revision, ["kernel.ts"])["build"]

    for field in (
        "declaration_fingerprint",
        "declaration_shape_fingerprint",
        "declaration_rename_fingerprint",
    ):
        value = symbol[field]
        assert len(value) == 64
        assert all(char in "0123456789abcdef" for char in value)


def test_declaration_name_only_change_preserves_rename_fingerprint(
    fingerprint_repo,
):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        "export function construct(value: number) { return value + 1; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "rename declaration only")
    after = analyze(repo, second, ["kernel.ts"])["construct"]

    assert before["declaration_fingerprint"] != after["declaration_fingerprint"]
    assert (
        before["declaration_rename_fingerprint"]
        == after["declaration_rename_fingerprint"]
    )


def test_body_change_changes_rename_fingerprint(fingerprint_repo):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        "export function build(value: number) { return value + 2; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "change body for rename fingerprint")
    after = analyze(repo, second, ["kernel.ts"])["build"]

    assert (
        before["declaration_rename_fingerprint"]
        != after["declaration_rename_fingerprint"]
    )


def test_parameter_change_changes_rename_fingerprint(fingerprint_repo):
    repo, first = fingerprint_repo
    before = analyze(repo, first, ["kernel.ts"])["build"]

    (repo / "kernel.ts").write_text(
        "export function build(input: number) { return input + 1; }\n",
        encoding="utf-8",
    )

    second = commit(repo, "change parameter for rename fingerprint")
    after = analyze(repo, second, ["kernel.ts"])["build"]

    assert (
        before["declaration_rename_fingerprint"]
        != after["declaration_rename_fingerprint"]
    )
