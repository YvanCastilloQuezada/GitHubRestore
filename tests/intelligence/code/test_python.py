import hashlib

import pytest

from are.intelligence.code.python import (
    PythonAnalysisError,
    analyze_python,
)


SOURCE = '''
import os
from pathlib import Path as P

VALUE = 10

class Geometry:
    def area(self, width, height=1):
        return width * height

async def build(name):
    return Geometry().area(2, 3)
'''


def test_extracts_python_symbols():
    result = analyze_python(SOURCE, "sample.py")

    names = {item.name for item in result.symbols}

    assert {"VALUE", "Geometry", "area", "build"} <= names


def test_extracts_qualified_names():
    result = analyze_python(SOURCE, "sample.py")

    names = {item.qualified_name for item in result.symbols}

    assert "Geometry.area" in names
    assert "build" in names


def test_extracts_imports_and_aliases():
    result = analyze_python(SOURCE, "sample.py")

    assert len(result.imports) == 2
    assert any(item.alias == "P" for item in result.imports)
    assert any(item.module == "os" for item in result.imports)


def test_extracts_calls():
    result = analyze_python(SOURCE, "sample.py")

    callees = {item.callee for item in result.calls}

    assert "Geometry" in callees
    assert "Geometry.area" in callees


def test_source_hash_is_reproducible():
    result = analyze_python(SOURCE, "sample.py")

    assert result.source_sha256 == hashlib.sha256(
        SOURCE.encode("utf-8")
    ).hexdigest()


def test_symbol_ids_are_deterministic():
    first = analyze_python(SOURCE, "sample.py")
    second = analyze_python(SOURCE, "sample.py")

    assert [s.symbol_id for s in first.symbols] == [
        s.symbol_id for s in second.symbols
    ]


def test_invalid_syntax_fails():
    with pytest.raises(PythonAnalysisError):
        analyze_python("def broken(:\n", "broken.py")


def test_invalid_path_fails():
    with pytest.raises(PythonAnalysisError):
        analyze_python("x = 1", "../outside.py")
