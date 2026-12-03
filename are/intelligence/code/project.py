from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

from .git_reader import GitObjectReader, GitReadError
from .git_provenance import GitProvenanceValidator, GitProvenanceError


class ProjectAnalysisError(ValueError):
    pass


def analyze_typescript_project(
    reader: GitObjectReader,
    revision: str,
    paths: list[str],
    compiler_path: str | Path | None = None,
    timeout: int = 120,
    max_files: int = 500,
    max_total_bytes: int = 16 * 1024 * 1024,
    support_paths: list[str] | None = None,
    max_support_files: int = 500,
    max_support_bytes: int = 16 * 1024 * 1024,
    compiler_options: dict | None = None,
) -> dict:
    """Analyze selected TypeScript files with explicit compiler-only support files."""
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ProjectAnalysisError("Invalid TypeScript analyzer timeout")

    for name, value in (
        ("max_files", max_files),
        ("max_total_bytes", max_total_bytes),
        ("max_support_files", max_support_files),
        ("max_support_bytes", max_support_bytes),
    ):
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ProjectAnalysisError(f"Invalid {name}")

    if not isinstance(paths, list):
        raise ProjectAnalysisError("Source paths must be a list")

    if not paths:
        raise ProjectAnalysisError("No source files selected")

    if any(not isinstance(path, str) or not path for path in paths):
        raise ProjectAnalysisError("Source paths must be non-empty strings")

    if len(paths) > max_files:
        raise ProjectAnalysisError(
            f"Selected file count exceeds maximum ({max_files})"
        )

    if len(paths) != len(set(paths)):
        raise ProjectAnalysisError("Duplicate source paths are not allowed")

    if support_paths is None:
        support_paths = []

    if not isinstance(support_paths, list):
        raise ProjectAnalysisError("Support paths must be a list")

    if any(
        not isinstance(path, str) or not path
        for path in support_paths
    ):
        raise ProjectAnalysisError("Support paths must be non-empty strings")

    if len(support_paths) > max_support_files:
        raise ProjectAnalysisError(
            f"Support file count exceeds maximum ({max_support_files})"
        )

    if len(support_paths) != len(set(support_paths)):
        raise ProjectAnalysisError("Duplicate support paths are not allowed")

    overlap = set(paths).intersection(support_paths)
    if overlap:
        raise ProjectAnalysisError(
            f"Selected and support paths overlap: {sorted(overlap)}"
        )

    allowed_extensions = (".ts", ".tsx", ".mts", ".cts")

    for source_path in paths:
        if not source_path.endswith(allowed_extensions):
            raise ProjectAnalysisError(
                f"Unsupported TypeScript source: {source_path}"
            )

    for support_path in support_paths:
        if not support_path.endswith(allowed_extensions):
            raise ProjectAnalysisError(
                f"Unsupported TypeScript support source: {support_path}"
            )

    if compiler_options is None:
        compiler_options = {}

    if not isinstance(compiler_options, dict):
        raise ProjectAnalysisError("compiler_options must be a dictionary")

    allowed_compiler_options = {
        "target", "module", "moduleResolution",
        "strict", "skipLibCheck", "noEmit",
        "baseUrl", "paths",
    }

    unknown_options = set(compiler_options) - allowed_compiler_options
    if unknown_options:
        raise ProjectAnalysisError(
            f"Unsupported compiler options: {sorted(unknown_options)}"
        )

    for key in ("strict", "skipLibCheck", "noEmit"):
        if key in compiler_options and not isinstance(compiler_options[key], bool):
            raise ProjectAnalysisError(f"Invalid compiler option: {key}")

    for key in ("target", "module", "moduleResolution", "baseUrl"):
        if key in compiler_options and (
            not isinstance(compiler_options[key], str)
            or not compiler_options[key]
        ):
            raise ProjectAnalysisError(f"Invalid compiler option: {key}")

    if "paths" in compiler_options:
        path_mappings = compiler_options["paths"]
        if not isinstance(path_mappings, dict):
            raise ProjectAnalysisError("compiler option paths must be a dictionary")
        for key, values in path_mappings.items():
            if (
                not isinstance(key, str)
                or not key
                or not isinstance(values, list)
                or not values
            ):
                raise ProjectAnalysisError("Invalid compiler option paths mapping")

            for value in values:
                if not isinstance(value, str) or not value or "\x00" in value:
                    raise ProjectAnalysisError("Invalid compiler option paths mapping")

                normalized = value.replace("\\", "/")
                is_windows_absolute = (
                    len(normalized) >= 2 and normalized[1] == ":"
                )

                if (
                    normalized.startswith("/")
                    or is_windows_absolute
                    or ".." in normalized.split("/")
                ):
                    raise ProjectAnalysisError(
                        "Compiler paths mappings must stay inside the virtual project"
                    )

    if "baseUrl" in compiler_options:
        base = compiler_options["baseUrl"]
        normalized_base = base.replace("\\", "/")
        is_windows_absolute = (
            len(normalized_base) >= 2 and normalized_base[1] == ":"
        )

        if (
            normalized_base.startswith("/")
            or is_windows_absolute
            or "\x00" in base
            or ".." in normalized_base.split("/")
        ):
            raise ProjectAnalysisError(
                "compiler option baseUrl must stay inside the virtual project"
            )

    compiler = compiler_path or os.environ.get("ARE_TYPESCRIPT_PATH")
    if not compiler:
        raise ProjectAnalysisError("TypeScript compiler is not configured")

    compiler = Path(compiler).expanduser()
    if compiler.is_dir():
        compiler = compiler / "lib" / "typescript.js"

    if not compiler.is_file():
        raise ProjectAnalysisError(f"Compiler not found: {compiler}")

    try:
        validator = GitProvenanceValidator(
            reader.repository,
            timeout=reader.timeout,
        )
        if Path(reader.repository).resolve() != Path(validator.repository).resolve():
            raise ProjectAnalysisError(
                "Git reader and provenance repository mismatch"
            )
        if getattr(reader, "_git_env", {}).get("GIT_NO_REPLACE_OBJECTS") != "1":
            raise ProjectAnalysisError(
                "Git reader does not disable replace objects"
            )

        # Resolve the caller's movable revision once. All reads use this SHA.
        commit = reader.resolve_commit(revision)
        validated_commit = validator.resolve_commit(commit)
        if validated_commit != commit:
            raise ProjectAnalysisError(
                "Git reader and provenance commit mismatch"
            )

        commit_record = validator.inspect_commit(commit)
        if commit_record.commit != commit:
            raise ProjectAnalysisError(
                "Git provenance returned a different commit"
            )
        if commit_record.repository_identity != validator.identity.identity_sha256:
            raise ProjectAnalysisError(
                "Git commit repository identity mismatch"
            )

        selected_blobs = reader.read_blobs_at_commit(
            commit,
            paths,
            max_total_bytes=max_total_bytes,
        )
        support_blobs = (
            reader.read_blobs_at_commit(
                commit,
                support_paths,
                max_total_bytes=max_support_bytes,
            )
            if support_paths
            else []
        )
    except (GitReadError, GitProvenanceError) as exc:
        raise ProjectAnalysisError(str(exc)) from exc

    expected_repository = str(Path(reader.repository).resolve())

    def decode_blobs(blobs, label):
        contents = {}
        evidence = []
        total_bytes = 0

        for blob in blobs:
            if blob.repository != expected_repository:
                raise ProjectAnalysisError(
                    f"Git repository mismatch in {label}: {blob.path}"
                )
            if blob.commit != commit:
                raise ProjectAnalysisError(
                    f"Git commit mismatch in {label}: {blob.path}"
                )
            if not blob.path.endswith(allowed_extensions):
                raise ProjectAnalysisError(
                    f"Unsupported TypeScript {label}: {blob.path}"
                )

            total_bytes += blob.size_bytes

            try:
                contents[blob.path] = blob.content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise ProjectAnalysisError(
                    f"Invalid UTF-8 {label}: {blob.path}"
                ) from exc

            evidence.append(blob.evidence())

        return contents, evidence, total_bytes

    files, provenance, selected_bytes = decode_blobs(
        selected_blobs, "source"
    )
    support_files, support_provenance, support_bytes = decode_blobs(
        support_blobs, "support source"
    )

    if selected_bytes > max_total_bytes:
        raise ProjectAnalysisError("Selected source byte limit exceeded")

    if support_bytes > max_support_bytes:
        raise ProjectAnalysisError("Support source byte limit exceeded")

    adapter = Path(__file__).with_name(
        "typescript_project_adapter.cjs"
    )

    payload = json.dumps(
        {
            "files": files,
            "support_files": support_files,
            "compiler_options": compiler_options,
        },
        ensure_ascii=False,
    )

    try:
        process = subprocess.run(
            ["node", str(adapter), str(compiler.resolve())],
            input=payload,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ProjectAnalysisError(str(exc)) from exc

    if process.returncode:
        raise ProjectAnalysisError(
            process.stderr.strip() or "Project analyzer failed"
        )

    try:
        result = json.loads(process.stdout)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ProjectAnalysisError(
            "Invalid JSON from TypeScript project adapter"
        ) from exc

    _validate_adapter_result(result, set(files))

    adapter_schema = result["schema"]
    result["schema"] = "ARE_TYPESCRIPT_PROJECT_0.4"
    result["adapter_schema"] = adapter_schema
    result["repository"] = expected_repository
    result["commit"] = commit
    result["git_provenance"] = {
        "schema": "ARE_GIT_PROJECT_PROVENANCE_0.1",
        "status": "VERIFIED",
        "repository_identity": validator.identity.evidence(),
        "commit": commit_record.evidence(),
        "production_readiness": "NO_GREEN",
    }
    result["source_provenance"] = provenance
    result["support_paths"] = sorted(support_files)
    result["support_provenance"] = support_provenance

    selected_paths = set(files)
    support_path_set = set(support_files)

    selected_resolved = []
    support_resolved = []
    unresolved = []

    for file in result["files"]:
        for item in file["imports"]:
            record = {
                "source_file": file["path"],
                "module": item["module"],
                "resolved_path": item["resolved_path"],
                "line": item["line"],
                "import_form": item["import_form"],
                "import_mode": item["import_mode"],
                "imported_names": [
                    dict(name) for name in item["imported_names"]
                ],
            }

            target_path = item["resolved_path"]

            if target_path in selected_paths:
                selected_resolved.append(record)
            elif target_path in support_path_set:
                support_resolved.append(record)
            else:
                unresolved.append(record)

    result["dependency_summary"] = {
        "internal_imports_resolved": len(selected_resolved),
        "support_imports_resolved": len(support_resolved),
        "external_or_unresolved_imports": len(unresolved),
        "resolved": selected_resolved + support_resolved,
        "selected_resolved": selected_resolved,
        "support_resolved": support_resolved,
        "unresolved": unresolved,
    }

    result["production_readiness"] = "NO_GREEN"
    return result


def _validate_adapter_result(result: object, selected_paths: set[str]) -> None:
    """Validate the TypeScript adapter contract before consuming its fields."""
    if not isinstance(result, dict):
        raise ProjectAnalysisError("TypeScript adapter result must be an object")

    if result.get("schema") != "ARE_TYPESCRIPT_PROJECT_0.3":
        raise ProjectAnalysisError("Unsupported TypeScript adapter schema")

    if not isinstance(result.get("parser"), str) or not isinstance(
        result.get("parser_version"), str
    ):
        raise ProjectAnalysisError("Invalid TypeScript adapter metadata")

    files = result.get("files")
    diagnostics = result.get("diagnostics")

    if not isinstance(files, list) or not isinstance(diagnostics, list):
        raise ProjectAnalysisError("Invalid TypeScript adapter collections")

    seen_paths = set()

    for item in files:
        if not isinstance(item, dict):
            raise ProjectAnalysisError("Invalid adapter file record")

        path = item.get("path")
        if not isinstance(path, str) or path not in selected_paths:
            raise ProjectAnalysisError("Unexpected adapter source path")

        if path in seen_paths:
            raise ProjectAnalysisError("Duplicate adapter file record")
        seen_paths.add(path)

        for field in ("symbols", "imports", "calls", "parse_diagnostics", "exports"):
            if not isinstance(item.get(field), list):
                raise ProjectAnalysisError(f"Invalid adapter field: files[].{field}")

        export_resolution = item.get("export_resolution")
        if export_resolution not in {"RESOLVED", "PARTIAL", "UNKNOWN"}:
            raise ProjectAnalysisError("Invalid export resolution state")

        seen_exports = set()
        has_unknown_export = False
        for exported in item["exports"]:
            if not isinstance(exported, dict):
                raise ProjectAnalysisError("Invalid adapter export record")
            name = exported.get("exported_name")
            kind = exported.get("export_kind")
            resolution = exported.get("resolution")
            declaration_id = exported.get("target_declaration_id")
            symbol_id = exported.get("target_symbol_id")
            if not isinstance(name, str) or not name:
                raise ProjectAnalysisError("Invalid exported name")
            if kind not in {"DIRECT_EXPORT", "RE_EXPORT", "STAR_RE_EXPORT", "UNKNOWN"}:
                raise ProjectAnalysisError("Invalid export kind")
            if resolution not in {"RESOLVED", "TARGET_NOT_IN_PROJECT", "UNKNOWN"}:
                raise ProjectAnalysisError("Invalid export target resolution")
            if declaration_id is not None and (
                not isinstance(declaration_id, str) or not declaration_id
            ):
                raise ProjectAnalysisError("Invalid export declaration identity")
            if symbol_id is not None and (
                not isinstance(symbol_id, str) or not symbol_id
            ):
                raise ProjectAnalysisError("Invalid export symbol identity")
            if resolution == "RESOLVED" and not declaration_id:
                raise ProjectAnalysisError("Resolved export requires declaration identity")
            if resolution in {"UNKNOWN", "TARGET_NOT_IN_PROJECT"} and declaration_id is not None:
                raise ProjectAnalysisError("Unresolved export cannot claim declaration identity inside the selected project")
            if resolution == "UNKNOWN":
                has_unknown_export = True
            export_key = (name, declaration_id, resolution)
            if export_key in seen_exports:
                raise ProjectAnalysisError("Duplicate adapter export record")
            seen_exports.add(export_key)

        if has_unknown_export and export_resolution == "RESOLVED":
            raise ProjectAnalysisError("Resolved export surface contains unknown export")
        if has_unknown_export and export_resolution != "PARTIAL":
            raise ProjectAnalysisError("Unknown export requires partial export surface state")

        for imported in item["imports"]:
            if not isinstance(imported, dict):
                raise ProjectAnalysisError("Invalid adapter import record")

            module = imported.get("module")
            if not isinstance(module, str) or not module:
                raise ProjectAnalysisError("Invalid import module")

            if "resolved_path" not in imported:
                raise ProjectAnalysisError("Missing resolved import path")

            resolved = imported["resolved_path"]
            if resolved is not None and not isinstance(resolved, str):
                raise ProjectAnalysisError("Invalid resolved import path")

            unresolved = imported.get("external_or_unresolved")
            if not isinstance(unresolved, bool):
                raise ProjectAnalysisError("Invalid import resolution flag")

            if unresolved != (resolved is None):
                raise ProjectAnalysisError("Inconsistent import resolution state")

            import_form = imported.get("import_form")
            if import_form not in {
                "NAMED", "DEFAULT", "NAMESPACE", "SIDE_EFFECT",
                "DEFAULT_NAMED", "DEFAULT_NAMESPACE",
            }:
                raise ProjectAnalysisError("Invalid import form")

            import_mode = imported.get("import_mode")
            if import_mode not in {"RUNTIME", "TYPE_ONLY", "MIXED"}:
                raise ProjectAnalysisError("Invalid import mode")

            imported_names = imported.get("imported_names")
            if not isinstance(imported_names, list):
                raise ProjectAnalysisError("Invalid imported names")

            if import_form == "SIDE_EFFECT" and imported_names:
                raise ProjectAnalysisError(
                    "Side-effect import cannot contain imported names"
                )

            if (
                import_form != "SIDE_EFFECT"
                and not imported_names
                and not unresolved
            ):
                raise ProjectAnalysisError(
                    "Resolved binding import must contain imported names"
                )

            observed_modes = set()
            for name in imported_names:
                if not isinstance(name, dict):
                    raise ProjectAnalysisError("Invalid imported name record")

                imported_name = name.get("imported")
                alias = name.get("alias")
                mode = name.get("mode")

                if not isinstance(imported_name, str) or not imported_name:
                    raise ProjectAnalysisError("Invalid imported symbol name")

                if not isinstance(alias, str) or not alias:
                    raise ProjectAnalysisError("Invalid imported symbol alias")

                if mode not in {"RUNTIME", "TYPE_ONLY"}:
                    raise ProjectAnalysisError("Invalid imported symbol mode")

                observed_modes.add(mode)

            expected_mode = (
                "RUNTIME" if not observed_modes
                else next(iter(observed_modes))
                if len(observed_modes) == 1
                else "MIXED"
            )
            if import_mode != expected_mode:
                raise ProjectAnalysisError(
                    "Inconsistent import mode and imported symbol modes"
                )

            line = imported.get("line")
            if isinstance(line, bool) or not isinstance(line, int) or line < 1:
                raise ProjectAnalysisError("Invalid import line")

        for diagnostic in item["parse_diagnostics"]:
            if not isinstance(diagnostic, dict):
                raise ProjectAnalysisError("Invalid parse diagnostic")

            if isinstance(diagnostic.get("code"), bool) or not isinstance(
                diagnostic.get("code"), int
            ):
                raise ProjectAnalysisError("Invalid parse diagnostic code")

            if not isinstance(diagnostic.get("message"), str):
                raise ProjectAnalysisError("Invalid parse diagnostic message")

    if seen_paths != selected_paths:
        raise ProjectAnalysisError("Adapter omitted selected source files")

    for diagnostic in diagnostics:
        if not isinstance(diagnostic, dict):
            raise ProjectAnalysisError("Invalid adapter diagnostic")

        if isinstance(diagnostic.get("code"), bool) or not isinstance(
            diagnostic.get("code"), int
        ):
            raise ProjectAnalysisError("Invalid diagnostic code")

        if not isinstance(diagnostic.get("message"), str):
            raise ProjectAnalysisError("Invalid diagnostic message")

        if not isinstance(diagnostic.get("category"), str):
            raise ProjectAnalysisError("Invalid diagnostic category")

        file_path = diagnostic.get("file")
        if not isinstance(file_path, str) or file_path not in selected_paths:
            raise ProjectAnalysisError("Invalid diagnostic file")

        line = diagnostic.get("line")
        if isinstance(line, bool) or not isinstance(line, int) or line < 1:
            raise ProjectAnalysisError("Invalid diagnostic line")
