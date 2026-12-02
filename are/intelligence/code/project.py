from __future__ import annotations

import json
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
) -> dict:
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

    try:
        blobs = reader.read_blobs(revision, paths)
    except GitReadError as exc:
        raise ProjectAnalysisError(str(exc)) from exc

    files = {}
    provenance = []

    for blob in blobs:
        if not blob.path.endswith((".ts", ".tsx", ".mts", ".cts")):
            raise ProjectAnalysisError(
                f"Unsupported TypeScript source: {blob.path}"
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
    except json.JSONDecodeError as exc:
        raise ProjectAnalysisError(
            "Invalid JSON from TypeScript project adapter"
        ) from exc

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
