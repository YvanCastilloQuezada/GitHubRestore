import pytest

from are.intelligence.code.genealogy import _compare_semantic_graphs_unchecked as compare_semantic_graphs


def declaration(
    identity,
    name,
    path,
    fingerprint,
    shape="shape-a",
    rename_fingerprint=None,
):
    return {
        "id": identity,
        "type": "DECLARATION",
        "declaration_id": identity,
        "name": name,
        "qualified_name": name,
        "kind": "function",
        "path": path,
        "declaration_fingerprint": fingerprint,
        "declaration_shape_fingerprint": shape,
        "declaration_rename_fingerprint": rename_fingerprint,
    }


def graph(commit, declarations):
    return {
        "schema": "ARE_CODE_SEMANTIC_GRAPH_0.2",
        "commit": commit,
        "nodes": declarations,
        "edges": [],
    }


def compare(left, right):
    return compare_semantic_graphs(
        graph("commit-a", left),
        graph("commit-b", right),
    )


def test_exact_content_same_location_is_unchanged():
    result = compare(
        [declaration("a1", "build", "kernel.ts", "hash-1")],
        [declaration("b1", "build", "kernel.ts", "hash-1")],
    )
    assert result["matches"][0]["classification"] == "UNCHANGED"
    assert result["matches"][0]["confidence"] == "HIGH"


def test_exact_content_new_path_is_moved():
    result = compare(
        [declaration("a1", "build", "old.ts", "hash-1")],
        [declaration("b1", "build", "new.ts", "hash-1")],
    )
    assert result["matches"][0]["classification"] == "MOVED"


def test_rename_fingerprint_identifies_real_rename():
    result = compare(
        [
            declaration(
                "a1", "build", "kernel.ts", "content-old",
                rename_fingerprint="rename-same",
            )
        ],
        [
            declaration(
                "b1", "construct", "kernel.ts", "content-new",
                rename_fingerprint="rename-same",
            )
        ],
    )

    assert len(result["matches"]) == 1
    match = result["matches"][0]
    assert match["classification"] == "RENAMED"
    assert match["confidence"] == "HIGH"
    assert "EXACT_RENAME_FINGERPRINT" in match["evidence"]
    assert match["base_fingerprint"] == "content-old"
    assert match["target_fingerprint"] == "content-new"


def test_same_location_with_changed_content_is_modified():
    result = compare(
        [declaration("a1", "build", "kernel.ts", "hash-1")],
        [declaration("b1", "build", "kernel.ts", "hash-2")],
    )
    assert result["matches"][0]["classification"] == "MODIFIED"
    assert result["matches"][0]["confidence"] == "MEDIUM"


def test_structural_similarity_alone_is_ambiguous():
    result = compare(
        [declaration("a1", "build", "old.ts", "hash-1", "same-shape")],
        [declaration("b1", "construct", "new.ts", "hash-2", "same-shape")],
    )
    assert len(result["matches"]) == 0
    assert len(result["ambiguous_matches"]) == 1
    assert result["ambiguous_matches"][0]["reason"] == (
        "STRUCTURAL_SIMILARITY_REQUIRES_MORE_EVIDENCE"
    )


def test_unmatched_declarations_are_added_and_deleted():
    result = compare(
        [declaration("a1", "oldFunction", "old.ts", "hash-old", "shape-old")],
        [declaration("b1", "newFunction", "new.ts", "hash-new", "shape-new")],
    )
    assert result["deleted_declarations"] == ["a1"]
    assert result["added_declarations"] == ["b1"]


def test_duplicate_exact_fingerprints_are_ambiguous():
    result = compare(
        [
            declaration("a1", "first", "a.ts", "same"),
            declaration("a2", "second", "b.ts", "same"),
        ],
        [declaration("b1", "third", "c.ts", "same")],
    )
    assert len(result["matches"]) == 0
    assert len(result["ambiguous_matches"]) == 1


def test_rejects_same_commit():
    with pytest.raises(ValueError, match="itself"):
        compare_semantic_graphs(
            graph("same", []),
            graph("same", []),
        )


def test_rename_fingerprint_collision_is_ambiguous():
    result = compare(
        [
            declaration(
                "a1", "build", "a.ts", "old-1",
                rename_fingerprint="same-rename",
            ),
            declaration(
                "a2", "build", "b.ts", "old-2",
                rename_fingerprint="same-rename",
            ),
        ],
        [
            declaration(
                "b1", "construct", "c.ts", "new-1",
                rename_fingerprint="same-rename",
            )
        ],
    )

    assert len(result["matches"]) == 0
    assert len(result["ambiguous_matches"]) == 1
    assert result["ambiguous_matches"][0]["reason"] == (
        "NON_UNIQUE_RENAME_FINGERPRINT"
    )


def test_rename_and_move_are_classified_together():
    result = compare(
        [
            declaration(
                "a1", "build", "old/kernel.ts", "content-old",
                rename_fingerprint="rename-same",
            )
        ],
        [
            declaration(
                "b1", "construct", "new/kernel.ts", "content-new",
                rename_fingerprint="rename-same",
            )
        ],
    )

    assert len(result["matches"]) == 1
    assert result["matches"][0]["classification"] == "MOVED_AND_RENAMED"
