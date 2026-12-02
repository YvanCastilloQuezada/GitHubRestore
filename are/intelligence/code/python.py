from __future__ import annotations

import ast
import hashlib
import sys
from pathlib import PurePosixPath

from .models import (
    CodeAnalysis,
    CodeCall,
    CodeImport,
    CodeSymbol,
    stable_id,
)


class PythonAnalysisError(ValueError):
    pass


def _call_name(node: ast.AST) -> str:
    parts = []
    current = node

    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value

    if isinstance(current, ast.Name):
        parts.append(current.id)
    elif isinstance(current, ast.Call):
        parts.append(_call_name(current.func))
    else:
        return "<dynamic>"

    return ".".join(reversed(parts))


def _signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    arguments = []

    positional = list(node.args.posonlyargs) + list(node.args.args)
    defaults_start = len(positional) - len(node.args.defaults)

    for index, argument in enumerate(positional):
        value = argument.arg
        if index >= defaults_start:
            value += "=<default>"
        arguments.append(value)

    if node.args.vararg:
        arguments.append("*" + node.args.vararg.arg)

    arguments.extend(argument.arg for argument in node.args.kwonlyargs)

    if node.args.kwarg:
        arguments.append("**" + node.args.kwarg.arg)

    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    return f"{prefix} {node.name}({', '.join(arguments)})"


class _Analyzer(ast.NodeVisitor):
    def __init__(self, path: str):
        self.path = path
        self.symbols = []
        self.imports = []
        self.calls = []
        self.scope = []
        self.diagnostics = []

    def _add_symbol(self, node, name, kind, signature="", exported=False):
        qualified = ".".join(self.scope + [name])
        symbol_key = f"{self.path}:{kind}:{qualified}"

        self.symbols.append(
            CodeSymbol(
                symbol_id=stable_id("python-symbol", symbol_key),
                name=name,
                qualified_name=qualified,
                kind=kind,
                path=self.path,
                line_start=getattr(node, "lineno", 1),
                line_end=getattr(node, "end_lineno", getattr(node, "lineno", 1)),
                signature=signature,
                exported=exported,
            )
        )

    def visit_ClassDef(self, node):
        self._add_symbol(
            node, node.name, "class",
            signature=f"class {node.name}",
            exported=not node.name.startswith("_"),
        )
        self.scope.append(node.name)
        for child in node.body:
            self.visit(child)
        self.scope.pop()

    def _visit_function(self, node):
        self._add_symbol(
            node,
            node.name,
            "async_function" if isinstance(node, ast.AsyncFunctionDef) else "function",
            signature=_signature(node),
            exported=not node.name.startswith("_"),
        )

        self.scope.append(node.name)
        for child in node.body:
            self.visit(child)
        self.scope.pop()

    visit_FunctionDef = _visit_function
    visit_AsyncFunctionDef = _visit_function

    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append(
                CodeImport(
                    path=self.path,
                    module=alias.name,
                    imported_name="*",
                    alias=alias.asname or "",
                    line=node.lineno,
                    import_kind="import",
                )
            )

    def visit_ImportFrom(self, node):
        module = "." * node.level + (node.module or "")
        for alias in node.names:
            self.imports.append(
                CodeImport(
                    path=self.path,
                    module=module,
                    imported_name=alias.name,
                    alias=alias.asname or "",
                    line=node.lineno,
                    import_kind="from_import",
                )
            )

    def visit_Call(self, node):
        self.calls.append(
            CodeCall(
                path=self.path,
                caller=".".join(self.scope) or "<module>",
                callee=_call_name(node.func),
                line=node.lineno,
                column=node.col_offset,
            )
        )
        self.generic_visit(node)

    def visit_Assign(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                self._add_symbol(
                    node,
                    target.id,
                    "variable",
                    exported=not target.id.startswith("_"),
                )
        self.generic_visit(node)

    def visit_AnnAssign(self, node):
        if isinstance(node.target, ast.Name):
            self._add_symbol(
                node,
                node.target.id,
                "variable",
                exported=not node.target.id.startswith("_"),
            )
        self.generic_visit(node)


def analyze_python(source: bytes | str, path: str) -> CodeAnalysis:
    if not path or path.startswith("/") or ".." in PurePosixPath(path).parts:
        raise PythonAnalysisError("Invalid source path")

    try:
        text = source.decode("utf-8") if isinstance(source, bytes) else source
    except UnicodeDecodeError as exc:
        raise PythonAnalysisError("Python source is not valid UTF-8") from exc

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    try:
        tree = ast.parse(text, filename=path, type_comments=True)
    except SyntaxError as exc:
        raise PythonAnalysisError(
            f"Syntax error at {exc.lineno}:{exc.offset}: {exc.msg}"
        ) from exc

    visitor = _Analyzer(path)
    visitor.visit(tree)

    return CodeAnalysis(
        schema="ARE_CODE_ANALYSIS_0.1",
        language="python",
        parser="python.ast",
        parser_version=sys.version.split()[0],
        source_path=path,
        source_sha256=digest,
        symbols=visitor.symbols,
        imports=visitor.imports,
        calls=visitor.calls,
        diagnostics=visitor.diagnostics,
    )
