from __future__ import annotations

import json
import math
import os
import subprocess
from pathlib import Path

from .git_reader import GitObjectReader, GitReadError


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
) -> dict:
    if (
        isinstance(timeout, bool)
        or not isinstance(timeout, (int, float))
        or not math.isfinite(timeout)
        or timeout <= 0
    ):
        raise ProjectAnalysisError("Invalid TypeScript analyzer timeout")

    if isinstance(max_files, bool) or not isinstance(max_files, int) or max_files <= 0:
        raise ProjectAnalysisError("Invalid max_files")

    if (
        isinstance(max_total_bytes, bool)
        or not isinstance(max_total_bytes, int)
        or max_total_bytes <= 0
    ):
        raise ProjectAnalysisError("Invalid max_total_bytes")

    compiler = compiler_path or os.environ.get("ARE_TYPESCRIPT_PATH")
    if not compiler:
        raise ProjectAnalysisError("TypeScript compiler is not configured")

    compiler = Path(compiler).expanduser()
    if compiler.is_dir():
        compiler = compiler / "lib" / "typescript.js"

    if not compiler.is_file():
        raise ProjectAnalysisError(f"Compiler not found: {compiler}")

    if not paths:
        raise ProjectAnalysisError("No source files selected")

    if not isinstance(paths, list):
        raise ProjectAnalysisError("Source paths must be a list")

    if len(paths) > max_files:
        raise ProjectAnalysisError(
            f"Selected file count exceeds maximum ({max_files})"
        )

    if any(not isinstance(path, str) for path in paths):
        raise ProjectAnalysisError("Source paths must be strings")

    if len(paths) != len(set(paths)):
        raise ProjectAnalysisError("Duplicate source paths are not allowed")

    try:
        blobs = reader.read_blobs(
            revision,
            paths,
            max_total_bytes=max_total_bytes,
        )
    except GitReadError as exc:
        raise ProjectAnalysisError(str(exc)) from exc

    files = {}
    provenance = []
    total_bytes = 0

    for blob in blobs:
        if not blob.path.endswith((".ts", ".tsx", ".mts", ".cts")):
            raise ProjectAnalysisError(
                f"Unsupported TypeScript source: {blob.path}"
            )

        total_bytes += blob.size_bytes
        if total_bytes > max_total_bytes:
            raise ProjectAnalysisError(
                f"Project source exceeds maximum size ({max_total_bytes} bytes)"
            )

        try:
            files[blob.path] = blob.content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ProjectAnalysisError(
                f"Invalid UTF-8 source: {blob.path}"
            ) from exc

        provenance.append(blob.evidence())

    adapter = Path(__file__).with_name(
        "typescript_project_adapter.cjs"
    )

    payload = json.dumps({"files": files}, ensure_ascii=False)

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

    result["repository"] = str(reader.repository)
    result["commit"] = reader.resolve_commit(revision)
    result["source_provenance"] = provenance

    resolved = []
    unresolved = []

    for file in result["files"]:
        for item in file["imports"]:
            record = {
                "source_file": file["path"],
                "module": item["module"],
                "resolved_path": item["resolved_path"],
                "line": item["line"],
            }
            (resolved if item["resolved_path"] else unresolved).append(record)

    result["dependency_summary"] = {
        "internal_imports_resolved": len(resolved),
        "external_or_unresolved_imports": len(unresolved),
        "resolved": resolved,
        "unresolved": unresolved,
    }

    result["production_readiness"] = "NO_GREEN"
    return result



def _validate_adapter_result(result: object, selected_paths: set[str]) -> None:
    """Validate the TypeScript adapter contract before consuming its fields."""
    if not isinstance(result, dict):
        raise ProjectAnalysisError("TypeScript adapter result must be an object")

    if result.get("schema") != "ARE_TYPESCRIPT_PROJECT_0.1":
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

        for field in ("symbols", "imports", "calls", "parse_diagnostics"):
            if not isinstance(item.get(field), list):
                raise ProjectAnalysisError(f"Invalid adapter field: files[].{field}")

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

            imported_names = imported.get("imported_names")
            if not isinstance(imported_names, list):
                raise ProjectAnalysisError("Invalid imported names")

            for name in imported_names:
                if not isinstance(name, dict):
                    raise ProjectAnalysisError("Invalid imported name record")

                imported_name = name.get("imported")
                alias = name.get("alias")

                if not isinstance(imported_name, str) or not imported_name:
                    raise ProjectAnalysisError("Invalid imported symbol name")

                if not isinstance(alias, str) or not alias:
                    raise ProjectAnalysisError("Invalid imported symbol alias")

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
