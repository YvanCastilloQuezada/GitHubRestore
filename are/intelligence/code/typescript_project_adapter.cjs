"use strict";

const fs = require("fs");
const path = require("path");

function main() {
  const ts = require(process.argv[2]);
  const input = JSON.parse(fs.readFileSync(0, "utf8"));

  const root = "/are-virtual";
  const files = new Map();

  for (const [name, content] of Object.entries(input.files)) {
    const absolute = path.posix.join(root, name);
    files.set(path.posix.normalize(absolute), content);
  }

  const options = {
    target: ts.ScriptTarget.Latest,
    module: ts.ModuleKind.CommonJS,
    moduleResolution: ts.ModuleResolutionKind.Node10,
    strict: true,
    skipLibCheck: true,
    noEmit: true,
  };

  const host = ts.createCompilerHost(options);
  const originalGetSourceFile = host.getSourceFile.bind(host);
  const originalFileExists = host.fileExists.bind(host);
  const originalReadFile = host.readFile.bind(host);

  host.fileExists = (name) =>
    files.has(path.posix.normalize(name)) || originalFileExists(name);

  host.readFile = (name) =>
    files.get(path.posix.normalize(name)) ?? originalReadFile(name);

  host.getSourceFile = (name, languageVersion, ...rest) => {
    const normalized = path.posix.normalize(name);
    if (files.has(normalized)) {
      return ts.createSourceFile(
        normalized,
        files.get(normalized),
        languageVersion,
        true
      );
    }
    return originalGetSourceFile(name, languageVersion, ...rest);
  };


  function resolveInternalModule(moduleName, containingFile) {
    if (!moduleName.startsWith(".")) return null;

    const base = path.posix.resolve(
      path.posix.dirname(containingFile),
      moduleName
    );

    const candidates = [
      base,
      base + ".ts",
      base + ".tsx",
      base + ".d.ts",
      base + ".mts",
      base + ".cts",
      path.posix.join(base, "index.ts"),
      path.posix.join(base, "index.tsx"),
    ];

    for (const candidate of candidates) {
      const normalized = path.posix.normalize(candidate);
      if (files.has(normalized)) return normalized;
    }

    return null;
  }

  function extensionOf(fileName) {
    if (fileName.endsWith(".tsx")) return ts.Extension.Tsx;
    if (fileName.endsWith(".d.ts")) return ts.Extension.Dts;
    if (fileName.endsWith(".mts")) return ts.Extension.Mts;
    if (fileName.endsWith(".cts")) return ts.Extension.Cts;
    return ts.Extension.Ts;
  }

  host.resolveModuleNames = (moduleNames, containingFile) =>
    moduleNames.map((moduleName) => {
      const resolved = resolveInternalModule(moduleName, containingFile);
      if (!resolved) return undefined;

      return {
        resolvedFileName: resolved,
        extension: extensionOf(resolved),
        isExternalLibraryImport: false,
      };
    });


  const rootNames = [...files.keys()];
  const program = ts.createProgram({ rootNames, options, host });
  const checker = program.getTypeChecker();

  const output = {
    schema: "ARE_TYPESCRIPT_PROJECT_0.1",
    parser: "typescript.compiler-api",
    parser_version: ts.version,
    files: [],
    diagnostics: [],
  };

  for (const sourceFile of program.getSourceFiles()) {
    if (!files.has(path.posix.normalize(sourceFile.fileName))) continue;

    const declarations = [];
    const imports = [];
    const calls = [];
    const scope = [];

    function nameOf(node) {
      return node.name && (
        ts.isIdentifier(node.name) ||
        ts.isPrivateIdentifier(node.name)
      ) ? node.name.text : null;
    }

    function visit(node) {
      const name = nameOf(node);
      const kind = {
        [ts.SyntaxKind.FunctionDeclaration]: "function",
        [ts.SyntaxKind.ClassDeclaration]: "class",
        [ts.SyntaxKind.InterfaceDeclaration]: "interface",
        [ts.SyntaxKind.TypeAliasDeclaration]: "type",
        [ts.SyntaxKind.EnumDeclaration]: "enum",
        [ts.SyntaxKind.MethodDeclaration]: "method",
        [ts.SyntaxKind.PropertyDeclaration]: "property",
        [ts.SyntaxKind.VariableDeclaration]: "variable",
      }[node.kind];

      if (kind && name) {
        const symbol = checker.getSymbolAtLocation(node.name);
        declarations.push({
          name,
          qualified_name: [...scope, name].join("."),
          kind,
          line: sourceFile.getLineAndCharacterOfPosition(
            node.getStart(sourceFile)
          ).line + 1,
          semantic_symbol: symbol
            ? checker.getFullyQualifiedName(symbol)
            : null,
        });
      }

      if (ts.isImportDeclaration(node)) {
        const moduleName = node.moduleSpecifier.text;
        const clause = node.importClause;
        const resolved = resolveInternalModule(
          moduleName,
          sourceFile.fileName
        );

        imports.push({
          module: moduleName,
          resolved_path: resolved
            ? path.posix.relative(root, resolved)
            : null,
          external_or_unresolved: !resolved,
          line: sourceFile.getLineAndCharacterOfPosition(
            node.getStart(sourceFile)
          ).line + 1,
          imported_names: clause && clause.namedBindings &&
            ts.isNamedImports(clause.namedBindings)
            ? clause.namedBindings.elements.map((e) => ({
                imported: e.propertyName
                  ? e.propertyName.text
                  : e.name.text,
                alias: e.name.text,
              }))
            : [],
        });
      }

      if (ts.isFunctionDeclaration(node) ||
          ts.isMethodDeclaration(node) ||
          ts.isConstructorDeclaration(node) ||
          ts.isArrowFunction(node) ||
          ts.isFunctionExpression(node)) {
        const scopeName = name || "<anonymous>";
        scope.push(scopeName);
        ts.forEachChild(node, visit);
        scope.pop();
        return;
      }

      if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
        const symbol = checker.getSymbolAtLocation(node.expression);
        const resolvedSymbol = symbol && (
          symbol.flags & ts.SymbolFlags.Alias
            ? checker.getAliasedSymbol(symbol)
            : symbol
        );

        calls.push({
          caller: scope.join(".") || "<module>",
          callee: node.expression.getText(sourceFile),
          resolved_symbol: resolvedSymbol
            ? checker.getFullyQualifiedName(resolvedSymbol)
            : null,
          line: sourceFile.getLineAndCharacterOfPosition(
            node.getStart(sourceFile)
          ).line + 1,
          call_kind: ts.isNewExpression(node) ? "new" : "call",
        });
      }

      ts.forEachChild(node, visit);
    }

    visit(sourceFile);

    output.files.push({
      path: path.posix.relative(root, sourceFile.fileName),
      symbols: declarations,
      imports,
      calls,
      parse_diagnostics: sourceFile.parseDiagnostics.map((d) => ({
        code: d.code,
        message: ts.flattenDiagnosticMessageText(d.messageText, "\n"),
      })),
    });
  }

  output.diagnostics = ts.getPreEmitDiagnostics(program)
    .filter((d) => d.file && files.has(path.posix.normalize(d.file.fileName)))
    .map((d) => ({
      code: d.code,
      category: ts.DiagnosticCategory[d.category],
      message: ts.flattenDiagnosticMessageText(d.messageText, "\n"),
      file: path.posix.relative(root, d.file.fileName),
      line: d.file.getLineAndCharacterOfPosition(d.start || 0).line + 1,
    }));

  process.stdout.write(JSON.stringify(output));
}

try {
  main();
} catch (error) {
  process.stderr.write(String(error.stack || error));
  process.exit(1);
}
