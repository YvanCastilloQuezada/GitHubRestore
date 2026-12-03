import copy

import pytest

from are.intelligence.code.project import (
    ProjectAnalysisError,
    _validate_adapter_result,
)


def valid_result():
    return {
        "schema": "ARE_TYPESCRIPT_PROJECT_0.3",
        "parser": "typescript.compiler-api",
        "parser_version": "5.x",
        "files": [
            {
                "path": "sample.ts",
                "symbols": [],
                "exports": [],
                "export_resolution": "RESOLVED",
                "imports": [
                    {
                        "module": "./kernel",
                        "resolved_path": "kernel.ts",
                        "external_or_unresolved": False,
                        "import_form": "NAMED",
                        "import_mode": "RUNTIME",
                        "imported_names": [
                            {
                                "imported": "translate",
                                "alias": "move",
                                "mode": "RUNTIME",
                            }
                        ],
                        "line": 1,
                    }
                ],
                "calls": [],
                "parse_diagnostics": [],
            }
        ],
        "diagnostics": [],
    }


def test_accepts_valid_adapter_contract():
    _validate_adapter_result(valid_result(), {"sample.ts"})


@pytest.mark.parametrize(
    "mutation",
    [
        lambda r: r["files"][0]["imports"][0].pop("resolved_path"),
        lambda r: r["files"][0]["imports"][0].update(
            external_or_unresolved="false"
        ),
        lambda r: r["files"][0]["imports"][0].update(
            imported_names="translate"
        ),
        lambda r: r["files"][0]["imports"][0].update(line=True),
        lambda r: r["files"][0]["parse_diagnostics"].append(
            {"code": True, "message": "invalid"}
        ),
        lambda r: r["diagnostics"].append(
            {
                "code": 1,
                "category": "Error",
                "message": "invalid",
                "file": "outside.ts",
                "line": 1,
            }
        ),
    ],
)
def test_rejects_malformed_adapter_contract(mutation):
    result = copy.deepcopy(valid_result())
    mutation(result)

    with pytest.raises(ProjectAnalysisError):
        _validate_adapter_result(result, {"sample.ts"})


def test_accepts_unresolved_import_with_null_path():
    result = valid_result()
    imported = result["files"][0]["imports"][0]
    imported["resolved_path"] = None
    imported["external_or_unresolved"] = True
    imported["imported_names"] = []

    _validate_adapter_result(result, {"sample.ts"})


def test_rejects_inconsistent_import_resolution_state():
    result = valid_result()
    imported = result["files"][0]["imports"][0]
    imported["resolved_path"] = "kernel.ts"
    imported["external_or_unresolved"] = True

    with pytest.raises(ProjectAnalysisError, match="Inconsistent"):
        _validate_adapter_result(result, {"sample.ts"})


def test_rejects_malformed_imported_name_record():
    result = valid_result()
    result["files"][0]["imports"][0]["imported_names"] = [
        {"imported": "translate"}
    ]

    with pytest.raises(ProjectAnalysisError):
        _validate_adapter_result(result, {"sample.ts"})


def test_accepts_import_alias_from_adapter():
    result = valid_result()
    names = result["files"][0]["imports"][0]["imported_names"]

    assert names == [{
        "imported": "translate",
        "alias": "move",
        "mode": "RUNTIME",
    }]
    _validate_adapter_result(result, {"sample.ts"})


def test_rejects_invalid_export_record():
    result = valid_result()
    result["files"][0]["exports"] = [{
        "exported_name": "build",
        "export_kind": "DIRECT_EXPORT",
        "target_declaration_id": None,
        "target_symbol_id": "sym:1",
        "resolution": "RESOLVED",
    }]
    with pytest.raises(ProjectAnalysisError, match="requires declaration identity"):
        _validate_adapter_result(result, {"sample.ts"})


def test_rejects_unknown_export_with_fabricated_identity():
    result = valid_result()
    result["files"][0]["exports"] = [{
        "exported_name": "build",
        "export_kind": "UNKNOWN",
        "target_declaration_id": "decl:fake",
        "target_symbol_id": None,
        "resolution": "UNKNOWN",
    }]
    with pytest.raises(ProjectAnalysisError, match="cannot claim declaration identity"):
        _validate_adapter_result(result, {"sample.ts"})


def test_accepts_export_target_outside_selected_project():
    result = valid_result()
    result["files"][0]["exports"] = [{
        "exported_name": "external",
        "export_kind": "RE_EXPORT",
        "target_declaration_id": None,
        "target_symbol_id": "sym:external",
        "resolution": "TARGET_NOT_IN_PROJECT",
    }]
    _validate_adapter_result(result, {"sample.ts"})
