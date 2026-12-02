from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path, PurePosixPath

from .models import (
    CodeAnalysis,
    CodeCall,
    CodeImport,
    CodeSymbol,
    stable_id,
)


class TypeScriptAnalysisError(ValueError):
    pass


def _compiler_path(value: str | Path | None) -> str:
    candidate = value or os.environ.get("ARE_TYPESCRIPT_PATH")

    if not candidate:
        raise TypeScriptAnalysisError(
            "Set ARE_TYPESCRIPT_PATH or pass compiler_path"
        )

    path = Path(candidate).expanduser()

    if path.is_dir():
        path = path / "lib" / "typescript.js"

    if not path.is_file():
        raise TypeScriptAnalysisError(
            f"TypeScript compiler not found: {path}"
        )

    return str(path.resolve())


def analyze_typescript(
    source: bytes | str,
    path: str,
    compiler_path: str | Path | None = None,
    timeout: int = 30,
) -> CodeAnalysis:
    if (
        not path
        or path.startswith("/")
        or ".." in PurePosixPath(path).parts
    ):
        raise TypeScriptAnalysisError("Invalid source path")

    try:
        text = source.decode("utf-8") if isinstance(source, bytes) else source
    except UnicodeDecodeError as exc:
        raise TypeScriptAnalysisError(
            "TypeScript source is not valid UTF-8"
        ) from exc

    compiler = _compiler_path(compiler_path)
    adapter = Path(__file__).with_name("typescript_adapter.cjs")

    payload = json.dumps(
        {"path": path, "source": text},
        ensure_ascii=False,
    )

    try:
        process = subprocess.run(
            ["node", str(adapter), compiler],
            input=payload,
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise TypeScriptAnalysisError(str(exc)) from exc

    if process.returncode != 0:
        raise TypeScriptAnalysisError(
            process.stderr.strip() or "TypeScript adapter failed"
        )

    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise TypeScriptAnalysisError(
            "TypeScript adapter returned invalid JSON"
        ) from exc

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    symbols = []
    for item in result["symbols"]:
        key = (
            f"{path}:{item['kind']}:{item['qualified_name']}"
        )
        symbols.append(
            CodeSymbol(
                symbol_id=stable_id("typescript-symbol", key),
                name=item["name"],
                qualified_name=item["qualified_name"],
                kind=item["kind"],
                path=path,
                line_start=item["line_start"],
                line_end=item["line_end"],
                signature=item["signature"],
                exported=item["exported"],
            )
        )

    imports = [
        CodeImport(
            path=path,
            module=item["module"],
            imported_name=item["imported_name"],
            alias=item["alias"],
            line=item["line"],
            import_kind=item["import_kind"],
        )
        for item in result["imports"]
    ]

    calls = [
        CodeCall(
            path=path,
            caller=item["caller"],
            callee=item["callee"],
            line=item["line"],
            column=item["column"],
        )
        for item in result["calls"]
    ]

    return CodeAnalysis(
        schema="ARE_CODE_ANALYSIS_0.1",
        language="typescript",
        parser=result["parser"],
        parser_version=result["parser_version"],
        source_path=path,
        source_sha256=digest,
        symbols=symbols,
        imports=imports,
        calls=calls,
        diagnostics=result["diagnostics"],
    )
