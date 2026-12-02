from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field


def stable_id(namespace: str, value: str) -> str:
    payload = f"{namespace}:{value}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class CodeSymbol:
    symbol_id: str
    name: str
    qualified_name: str
    kind: str
    path: str
    line_start: int
    line_end: int
    signature: str = ""
    exported: bool = False


@dataclass(frozen=True)
class CodeImport:
    path: str
    module: str
    imported_name: str
    alias: str
    line: int
    import_kind: str


@dataclass(frozen=True)
class CodeCall:
    path: str
    caller: str
    callee: str
    line: int
    column: int


@dataclass
class CodeAnalysis:
    schema: str
    language: str
    parser: str
    parser_version: str
    source_path: str
    source_sha256: str
    symbols: list[CodeSymbol] = field(default_factory=list)
    imports: list[CodeImport] = field(default_factory=list)
    calls: list[CodeCall] = field(default_factory=list)
    diagnostics: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "schema": self.schema,
            "language": self.language,
            "parser": self.parser,
            "parser_version": self.parser_version,
            "source_path": self.source_path,
            "source_sha256": self.source_sha256,
            "symbols": [asdict(item) for item in self.symbols],
            "imports": [asdict(item) for item in self.imports],
            "calls": [asdict(item) for item in self.calls],
            "diagnostics": self.diagnostics,
        }

    def canonical_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
