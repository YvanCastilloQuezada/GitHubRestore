import os
from pathlib import Path

import pytest

from are.intelligence.code.typescript import (
    TypeScriptAnalysisError,
    analyze_typescript,
)


COMPILER = os.environ.get("ARE_TYPESCRIPT_PATH")

if not COMPILER:
    candidate = Path(
        "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript"
    )
    if candidate.exists():
        COMPILER = str(candidate)

pytestmark = pytest.mark.skipif(
    not COMPILER,
    reason="TypeScript compiler not configured",
)


SOURCE = """
import { readFile as read } from "node:fs";

export interface Point {
    x: number;
    y: number;
}

export type PointPair = [Point, Point];

export class Geometry {
    area(width: number, height: number = 1): number {
        return width * height;
    }
}

export function build(point: Point): Geometry {
    const calculate = (x: number) => x * 2;
    const result = new Geometry();
    calculate(point.x);
    read("input.txt");
    return result;
}

export const transform = (value: number) => value + 1;
"""


def test_extracts_typescript_declarations():
    result = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    names = {item.name for item in result.symbols}

    assert {
        "Point",
        "PointPair",
        "Geometry",
        "area",
        "build",
        "calculate",
        "result",
        "transform",
    } <= names


def test_extracts_exports():
    result = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    exported = {
        item.name for item in result.symbols if item.exported
    }

    assert {"Point", "PointPair", "Geometry", "build", "transform"} <= exported


def test_extracts_import_alias():
    result = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    assert any(
        item.module == "node:fs"
        and item.imported_name == "readFile"
        and item.alias == "read"
        for item in result.imports
    )


def test_extracts_calls():
    result = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    callees = {item.callee for item in result.calls}

    assert "Geometry" in callees
    assert "calculate" in callees
    assert "read" in callees


def test_parser_version_is_reported():
    result = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    assert result.parser_version.startswith("5.")


def test_source_hash_is_reproducible():
    first = analyze_typescript(SOURCE, "sample.ts", COMPILER)
    second = analyze_typescript(SOURCE, "sample.ts", COMPILER)

    assert first.source_sha256 == second.source_sha256


def test_syntax_errors_are_reported():
    result = analyze_typescript(
        "export function broken( {",
        "broken.ts",
        COMPILER,
    )

    assert result.diagnostics


def test_rejects_invalid_path():
    with pytest.raises(TypeScriptAnalysisError):
        analyze_typescript(SOURCE, "../outside.ts", COMPILER)


def test_rejects_missing_compiler():
    with pytest.raises(TypeScriptAnalysisError):
        analyze_typescript(SOURCE, "sample.ts", "/missing/typescript.js")
