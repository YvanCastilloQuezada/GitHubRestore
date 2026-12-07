import copy
import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_provenance import GitProvenanceValidator, GitProvenanceError
from are.intelligence.code.genealogy import compare_semantic_graphs, trace_semantic_genealogy
from are.intelligence.code.capability_discovery import discover_capabilities
from are.intelligence.code import capability_discovery as discovery_module


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    ).stdout.strip()


def commit(repo, name, content):
    (repo / "source.txt").write_text(content, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", name)
    return git(repo, "rev-parse", "HEAD")


def make_repo(path):
    path.mkdir()
    git(path, "init", "-b", "main")
    git(path, "config", "user.email", "are-test@example.invalid")
    git(path, "config", "user.name", "ARE C2-B2 Test")
    first = commit(path, "first", "one")
    second = commit(path, "second", "two")
    return first, second


def graph(validator, commit_id, *, declarations=None):
    return {
        "schema": "ARE_CODE_SEMANTIC_GRAPH_0.2",
        "repository": str(validator.repository),
        "commit": commit_id,
        "git_provenance": {
            "schema": "ARE_GIT_PROJECT_PROVENANCE_0.1",
            "status": "VERIFIED",
            "repository_identity": validator.identity.evidence(),
            "commit": validator.inspect_commit(commit_id).evidence(),
            "production_readiness": "NO_GREEN",
        },
        "nodes": declarations or [],
        "edges": [],
        "diagnostics": [],
        "production_readiness": "NO_GREEN",
    }


def test_public_apis_accept_real_ancestral_provenance(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)

    compared = compare_semantic_graphs(left, right, provenance_validator=validator)
    traced = trace_semantic_genealogy([left, right], provenance_validator=validator)
    discovered = discover_capabilities(right, traced, provenance_validator=validator)

    assert compared["git_sequence_provenance"]["status"] == "VALIDATED"
    assert traced["repository_identity"] == validator.identity.identity_sha256
    assert discovered["git_provenance"] == right["git_provenance"]
    assert discovered["production_readiness"] == "NO_GREEN"


def test_graph_without_provenance_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)
    left.pop("git_provenance")
    with pytest.raises(GitProvenanceError):
        compare_semantic_graphs(left, right, provenance_validator=validator)


def test_foreign_repository_graph_is_rejected(tmp_path):
    repo_a, repo_b = tmp_path / "a", tmp_path / "b"
    first, _ = make_repo(repo_a)
    make_repo(repo_b)
    validator_a, validator_b = GitProvenanceValidator(repo_a), GitProvenanceValidator(repo_b)
    foreign = graph(validator_b, first)
    with pytest.raises(GitProvenanceError):
        discover_capabilities(foreign, provenance_validator=validator_a)


def test_substituted_repository_identity_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)
    left["git_provenance"]["repository_identity"]["identity_sha256"] = "0" * 64
    with pytest.raises(GitProvenanceError):
        compare_semantic_graphs(left, right, provenance_validator=validator)


def test_altered_commit_evidence_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)
    right["git_provenance"]["commit"]["parents"] = []
    with pytest.raises(GitProvenanceError):
        compare_semantic_graphs(left, right, provenance_validator=validator)


def test_non_ancestral_commits_are_rejected(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-b", "main")
    git(repo, "config", "user.email", "are-test@example.invalid")
    git(repo, "config", "user.name", "ARE C2-B2 Test")
    root = commit(repo, "root", "root")
    git(repo, "checkout", "-b", "side")
    side = commit(repo, "side", "side")
    git(repo, "checkout", "main")
    main = commit(repo, "main", "main")
    validator = GitProvenanceValidator(repo)
    with pytest.raises(GitProvenanceError):
        trace_semantic_genealogy(
            [graph(validator, side), graph(validator, main)],
            provenance_validator=validator,
        )


def test_duplicate_commits_are_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    with pytest.raises(GitProvenanceError):
        trace_semantic_genealogy(
            [graph(validator, first), graph(validator, first)],
            provenance_validator=validator,
        )


def test_genealogy_from_another_repository_is_rejected(tmp_path):
    repo_a, repo_b = tmp_path / "a", tmp_path / "b"
    a1, a2 = make_repo(repo_a)
    b1, b2 = make_repo(repo_b)
    va, vb = GitProvenanceValidator(repo_a), GitProvenanceValidator(repo_b)
    foreign_genealogy = trace_semantic_genealogy(
        [graph(vb, b1), graph(vb, b2)], provenance_validator=vb
    )
    with pytest.raises(GitProvenanceError):
        discover_capabilities(graph(va, a2), foreign_genealogy, provenance_validator=va)


def test_genealogy_sequence_evidence_tampering_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    genealogy = trace_semantic_genealogy(
        [graph(validator, first), graph(validator, second)],
        provenance_validator=validator,
    )
    genealogy["git_sequence_provenance"]["ancestry_checks"][0]["is_ancestor"] = False
    with pytest.raises(GitProvenanceError):
        discover_capabilities(graph(validator, second), genealogy, provenance_validator=validator)


def test_wrong_provenance_schema_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)

    left["git_provenance"]["schema"] = "WRONG_SCHEMA"

    with pytest.raises(GitProvenanceError, match="schema"):
        compare_semantic_graphs(
            left, right, provenance_validator=validator
        )


def test_unverified_provenance_status_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)

    left["git_provenance"]["status"] = "PENDING"

    with pytest.raises(GitProvenanceError, match="VERIFIED"):
        compare_semantic_graphs(
            left, right, provenance_validator=validator
        )


def test_abbreviated_graph_commit_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)

    abbreviated = first[:12]
    malformed_graph = graph(validator, abbreviated)
    valid_graph = graph(validator, second)

    with pytest.raises(GitProvenanceError, match="canonical full object ID"):
        compare_semantic_graphs(
            malformed_graph,
            valid_graph,
            provenance_validator=validator,
        )


def test_genealogy_commit_provenance_tampering_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)

    genealogy = trace_semantic_genealogy(
        [graph(validator, first), graph(validator, second)],
        provenance_validator=validator,
    )

    # Break the shared in-memory reference so only the standalone
    # git_commit_provenance evidence is modified.
    genealogy["git_commit_provenance"] = copy.deepcopy(
        genealogy["git_commit_provenance"]
    )
    genealogy["git_commit_provenance"][0]["parents"] = ["0" * 40]

    with pytest.raises(GitProvenanceError, match="commit evidence does not match Git"):
        discover_capabilities(
            graph(validator, second),
            genealogy,
            provenance_validator=validator,
        )


def test_public_apis_require_explicit_provenance_validator(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)

    with pytest.raises(TypeError):
        compare_semantic_graphs(left, right)

    with pytest.raises(TypeError):
        trace_semantic_genealogy([left, right])

    with pytest.raises(TypeError):
        discover_capabilities(right)


def test_malformed_graph_provenance_is_rejected(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)
    left, right = graph(validator, first), graph(validator, second)

    left["git_provenance"] = ["not", "an", "object"]

    with pytest.raises(GitProvenanceError, match="provenance"):
        compare_semantic_graphs(
            left, right, provenance_validator=validator
        )

def test_genealogy_provenance_evidence_is_independent(tmp_path):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)

    genealogy = trace_semantic_genealogy(
        [graph(validator, first), graph(validator, second)],
        provenance_validator=validator,
    )

    sequence_commits = genealogy["git_sequence_provenance"]["commits"]
    standalone_commits = genealogy["git_commit_provenance"]

    assert sequence_commits is not standalone_commits
    assert sequence_commits[0] is not standalone_commits[0]

    original_sequence_parents = list(sequence_commits[0]["parents"])

    standalone_commits[0]["parents"] = ["0" * len(first)]

    assert sequence_commits[0]["parents"] == original_sequence_parents

    sequence_commits[0]["parents"] = ["f" * len(first)]

    assert standalone_commits[0]["parents"] == ["0" * len(first)]

def test_discovery_provenance_outputs_are_independent(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    first, second = make_repo(repo)
    validator = GitProvenanceValidator(repo)

    source_graph = graph(validator, second)
    source_genealogy = trace_semantic_genealogy(
        [graph(validator, first), source_graph],
        provenance_validator=validator,
    )

    # Isolate the public wrapper's evidence propagation from candidate algorithms.
    monkeypatch.setattr(
        discovery_module,
        "_discover_capabilities_unchecked",
        lambda graph, genealogy: {"candidates": [{}, {}]},
    )

    discovered = discover_capabilities(
        source_graph,
        source_genealogy,
        provenance_validator=validator,
    )

    candidate_a, candidate_b = discovered["candidates"]

    assert discovered["git_provenance"] is not source_graph["git_provenance"]
    assert discovered["genealogy_git_sequence_provenance"] is not (
        source_genealogy["git_sequence_provenance"]
    )

    assert candidate_a["git_provenance"] is not discovered["git_provenance"]
    assert candidate_b["git_provenance"] is not candidate_a["git_provenance"]

    assert candidate_a["genealogy_git_sequence_provenance"] is not (
        discovered["genealogy_git_sequence_provenance"]
    )
    assert candidate_b["genealogy_git_sequence_provenance"] is not (
        candidate_a["genealogy_git_sequence_provenance"]
    )

    discovered["git_provenance"]["repository_identity"]["identity_sha256"] = "0" * 64
    assert source_graph["git_provenance"]["repository_identity"]["identity_sha256"] != "0" * 64
    assert candidate_a["git_provenance"]["repository_identity"]["identity_sha256"] != "0" * 64

    discovered["genealogy_git_sequence_provenance"]["ancestry_checks"][0]["is_ancestor"] = False
    assert source_genealogy["git_sequence_provenance"]["ancestry_checks"][0]["is_ancestor"] is True
    assert candidate_a["genealogy_git_sequence_provenance"]["ancestry_checks"][0]["is_ancestor"] is True

    candidate_a["git_provenance"]["status"] = "TAMPERED"
    candidate_a["genealogy_git_sequence_provenance"]["status"] = "TAMPERED"

    assert candidate_b["git_provenance"]["status"] == "VERIFIED"
    assert candidate_b["genealogy_git_sequence_provenance"]["status"] == "VALIDATED"
