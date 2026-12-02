"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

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

  // Identity registry: symbol identity belongs to this TypeChecker run.
  const symbolIds = new WeakMap();

  function canonicalDeclaration(node) {
    if (
      (ts.isArrowFunction(node) || ts.isFunctionExpression(node)) &&
      ts.isVariableDeclaration(node.parent) &&
      node.parent.initializer === node
    ) {
      return node.parent;
    }
    return node;
  }

  function declarationFingerprints(node) {
    const declaration = canonicalDeclaration(node);
    const source = declaration.getSourceFile();

    // Canonical lexical representation:
    // TypeScript scanner skips whitespace and comments while preserving
    // meaningful token kinds and token text.
    const declarationText = declaration.getText(source);

    const scanner = ts.createScanner(
      ts.ScriptTarget.Latest,
      true,
      ts.LanguageVariant.Standard,
      declarationText
    );

    const contentTokens = [];

    while (true) {
      const token = scanner.scan();

      if (token === ts.SyntaxKind.EndOfFileToken) {
        break;
      }

      contentTokens.push([
        ts.SyntaxKind[token],
        scanner.getTokenText(),
      ]);
    }

    const normalized = JSON.stringify(contentTokens);

    // Rename fingerprint: normalize only the declaration's own identifier.
    // Parameters, body identifiers, calls and literals remain significant.
    const declaredName = declaration.name;
    const nameStart = declaredName
      ? declaredName.getStart(source) - declaration.getStart(source)
      : -1;
    const nameEnd = declaredName
      ? declaredName.getEnd() - declaration.getStart(source)
      : -1;

    const renameTokens = [];
    const renameScanner = ts.createScanner(
      ts.ScriptTarget.Latest,
      true,
      ts.LanguageVariant.Standard,
      declarationText
    );

    while (true) {
      const token = renameScanner.scan();
      if (token === ts.SyntaxKind.EndOfFileToken) break;

      const tokenStart = renameScanner.getTokenPos();
      const tokenEnd = renameScanner.getTextPos();

      if (
        declaredName &&
        tokenStart === nameStart &&
        tokenEnd === nameEnd &&
        (token === ts.SyntaxKind.Identifier ||
         token === ts.SyntaxKind.PrivateIdentifier)
      ) {
        renameTokens.push(["DECLARATION_NAME", "<DECLARATION_NAME>"]);
      } else {
        renameTokens.push([
          ts.SyntaxKind[token],
          renameScanner.getTokenText(),
        ]);
      }
    }

    const renameNormalized = JSON.stringify(renameTokens);

    const shapeParts = [];

    function collectShape(current) {
      if (
        ts.isIdentifier(current) ||
        ts.isPrivateIdentifier(current)
      ) {
        shapeParts.push("IDENTIFIER");
        return;
      }

      if (ts.isStringLiteral(current)) {
        shapeParts.push("STRING_LITERAL");
        return;
      }

      if (ts.isNumericLiteral(current)) {
        shapeParts.push("NUMERIC_LITERAL");
        return;
      }

      if (ts.isNoSubstitutionTemplateLiteral(current)) {
        shapeParts.push("TEMPLATE_LITERAL");
        return;
      }

      shapeParts.push(ts.SyntaxKind[current.kind]);

      ts.forEachChild(current, collectShape);
    }

    collectShape(declaration);

    const shape = shapeParts.join("|");

    const contentFingerprint = crypto.createHash("sha256")
      .update(normalized)
      .digest("hex");

    const shapeFingerprint = crypto.createHash("sha256")
      .update(shape)
      .digest("hex");

    const renameFingerprint = crypto.createHash("sha256")
      .update(renameNormalized)
      .digest("hex");

    return {
      declaration_fingerprint: contentFingerprint,
      declaration_shape_fingerprint: shapeFingerprint,
      declaration_rename_fingerprint: renameFingerprint,
    };
  }

  function declarationIdentity(node) {
    const declaration = canonicalDeclaration(node);
    const source = declaration.getSourceFile();
    const file = path.posix.relative(root, source.fileName);
    const start = declaration.getStart(source);
    const end = declaration.getEnd();
    const kind = ts.SyntaxKind[declaration.kind];

    const identity = JSON.stringify([file, start, end, kind]);
    const digest = crypto.createHash("sha256")
      .update(identity)
      .digest("hex");

    return {
      declaration_id: `decl:${digest}`,
      declaration_file: file,
      declaration_start: start,
      declaration_end: end,
      declaration_kind: kind,
      ...declarationFingerprints(declaration)
    };
  }

  function symbolForDeclaration(node) {
    const declaration = canonicalDeclaration(node);

    if (declaration.name) {
      return checker.getSymbolAtLocation(declaration.name);
    }

    return checker.getSymbolAtLocation(declaration);
  }

  function symbolIdFor(symbol) {
    if (!symbol) return null;

    if (symbol.flags & ts.SymbolFlags.Alias) {
      try {
        symbol = checker.getAliasedSymbol(symbol);
      } catch (_) {
        return null;
      }
    }

    const cached = symbolIds.get(symbol);
    if (cached) return cached;

    const declarations = (symbol.declarations || [])
      .map((declaration) => declarationIdentity(declaration).declaration_id)
      .sort();

    // A symbol without declarations is not assigned a fabricated identity.
    if (!declarations.length) return null;

    const digest = crypto.createHash("sha256")
      .update(JSON.stringify(declarations))
      .digest("hex");

    const id = `sym:${digest}`;
    symbolIds.set(symbol, id);
    return id;
  }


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


    function scopeName(node) {
      const name = nameOf(node);
      if (name) return name;

      if (ts.isConstructorDeclaration(node)) return "constructor";

      if (
        (ts.isArrowFunction(node) || ts.isFunctionExpression(node)) &&
        ts.isVariableDeclaration(node.parent) &&
        node.parent.initializer === node
      ) {
        return nameOf(node.parent) || "<anonymous>";
      }

      const line = sourceFile.getLineAndCharacterOfPosition(
        node.getStart(sourceFile)
      ).line + 1;

      return `<anonymous@${line}>`;
    }

    function visit(node, scope = []) {
      const name = nameOf(node);
      const kind = {
        [ts.SyntaxKind.FunctionDeclaration]: "function",
        [ts.SyntaxKind.ClassDeclaration]: "class",
        [ts.SyntaxKind.InterfaceDeclaration]: "interface",
        [ts.SyntaxKind.TypeAliasDeclaration]: "type",
        [ts.SyntaxKind.EnumDeclaration]: "enum",
        [ts.SyntaxKind.MethodDeclaration]: "method",
        [ts.SyntaxKind.PropertyDeclaration]: "property",
        [ts.SyntaxKind.Constructor]: "constructor",
        [ts.SyntaxKind.GetAccessor]: "getter",
        [ts.SyntaxKind.SetAccessor]: "setter",
        [ts.SyntaxKind.VariableDeclaration]: "variable",
        [ts.SyntaxKind.ModuleDeclaration]: "module",
      }[node.kind];

      if (kind && name) {
        let actualKind = kind;

        if (
          kind === "variable" &&
          node.initializer &&
          (
            ts.isArrowFunction(node.initializer) ||
            ts.isFunctionExpression(node.initializer)
          )
        ) {
          actualKind = "function_variable";
        }

        const symbol = symbolForDeclaration(node);
        const identity = declarationIdentity(node);

        declarations.push({
          name,
          qualified_name: [...scope, name].join("."),
          kind: actualKind,
          line: sourceFile.getLineAndCharacterOfPosition(
            node.getStart(sourceFile)
          ).line + 1,
          semantic_symbol: symbol
            ? checker.getFullyQualifiedName(symbol)
            : null,
          symbol_id: symbolIdFor(symbol),
          ...identity,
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

      if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
        const signature = ts.isCallExpression(node)
          ? checker.getResolvedSignature(node)
          : checker.getResolvedSignature(node);

        const selectedDeclaration = signature
          ? signature.getDeclaration()
          : null;

        const selectedSymbol = selectedDeclaration
          ? symbolForDeclaration(selectedDeclaration)
          : checker.getSymbolAtLocation(node.expression);

        const identity = selectedDeclaration
          ? declarationIdentity(selectedDeclaration)
          : null;

        const location = sourceFile.getLineAndCharacterOfPosition(
          node.getStart(sourceFile)
        );

        calls.push({
          caller: scope.join(".") || "<module>",
          callee: node.expression.getText(sourceFile),
          resolved_symbol: selectedSymbol
            ? checker.getFullyQualifiedName(
                selectedSymbol.flags & ts.SymbolFlags.Alias
                  ? checker.getAliasedSymbol(selectedSymbol)
                  : selectedSymbol
              )
            : null,
          resolved_symbol_id: symbolIdFor(selectedSymbol),
          resolved_declaration_id: identity
            ? identity.declaration_id
            : null,
          resolved_declaration_file: identity
            ? identity.declaration_file
            : null,
          resolved_declaration_start: identity
            ? identity.declaration_start
            : null,
          resolved_declaration_end: identity
            ? identity.declaration_end
            : null,
          signature_resolved: Boolean(signature),
          declaration_selected: Boolean(selectedDeclaration),
          line: location.line + 1,
          column: location.character,
          call_kind: ts.isNewExpression(node) ? "new" : "call",
        });
      }

      let childScope = scope;

      if (
        ts.isClassDeclaration(node) ||
        ts.isClassExpression(node) ||
        ts.isModuleDeclaration(node) ||
        ts.isEnumDeclaration(node) ||
        ts.isFunctionDeclaration(node) ||
        ts.isMethodDeclaration(node) ||
        ts.isConstructorDeclaration(node) ||
        ts.isGetAccessorDeclaration(node) ||
        ts.isSetAccessorDeclaration(node) ||
        ts.isArrowFunction(node) ||
        ts.isFunctionExpression(node)
      ) {
        childScope = [...scope, scopeName(node)];
      }

      ts.forEachChild(node, (child) => visit(child, childScope));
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
