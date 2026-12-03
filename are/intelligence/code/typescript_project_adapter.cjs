"use strict";

const fs = require("fs");
const path = require("path");
const crypto = require("crypto");

function main() {
  const ts = require(process.argv[2]);
  const input = JSON.parse(fs.readFileSync(0, "utf8"));

  const root = "/are-virtual";
  const selectedFiles = new Map();
  const supportFiles = new Map();
  const compilerFiles = new Map();
  const selectedPaths = new Set();
  const supportPaths = new Set();

  function resolveInputPath(name, kind) {
    if (typeof name !== "string" || name.length === 0) {
      throw new Error("Invalid " + kind + " path");
    }

    if (name.includes("\0") || name.startsWith("/")) {
      throw new Error("Unsafe " + kind + " path: " + name);
    }

    const segments = name.split("/");

    if (segments.some(
      (part) => part === "" || part === "." || part === ".."
    )) {
      throw new Error("Unsafe " + kind + " path: " + name);
    }

    return path.posix.join(root, ...segments);
  }

  function loadInputFiles(source, kind, destination, pathSet) {
    if (
      source === null ||
      typeof source !== "object" ||
      Array.isArray(source)
    ) {
      throw new Error("Invalid " + kind + " files collection");
    }

    for (const [name, content] of Object.entries(source)) {
      if (typeof content !== "string") {
        throw new Error("Invalid content for " + kind + " file: " + name);
      }

      const absolute = resolveInputPath(name, kind);

      if (pathSet.has(absolute)) {
        throw new Error("Duplicate normalized " + kind + " path: " + name);
      }

      if (compilerFiles.has(absolute)) {
        throw new Error("Selected/support file overlap: " + name);
      }

      pathSet.add(absolute);
      destination.set(absolute, content);
      compilerFiles.set(absolute, content);
    }
  }

  if (
    !input ||
    typeof input !== "object" ||
    Array.isArray(input)
  ) {
    throw new Error("Invalid adapter input");
  }

  loadInputFiles(
    input.files || {},
    "selected",
    selectedFiles,
    selectedPaths
  );

  if (selectedFiles.size === 0) {
    throw new Error("No selected source files");
  }

  loadInputFiles(
    input.support_files || {},
    "support",
    supportFiles,
    supportPaths
  );

  const requestedOptions = input.compiler_options || {};

  const enumValue = (value, values, label) => {
    if (value === undefined) return undefined;
    if (!Object.prototype.hasOwnProperty.call(values, value)) {
      throw new Error("Unsupported TypeScript " + label + ": " + value);
    }
    return values[value];
  };

  const options = {
    target: enumValue(requestedOptions.target, {
      ES5: ts.ScriptTarget.ES5,
      ES2015: ts.ScriptTarget.ES2015,
      ES2017: ts.ScriptTarget.ES2017,
      ES2020: ts.ScriptTarget.ES2020,
      ES2022: ts.ScriptTarget.ES2022,
      ESNext: ts.ScriptTarget.ESNext,
      Latest: ts.ScriptTarget.Latest,
    }, "target") ?? ts.ScriptTarget.Latest,

    module: enumValue(requestedOptions.module, {
      CommonJS: ts.ModuleKind.CommonJS,
      ESNext: ts.ModuleKind.ESNext,
      ES2020: ts.ModuleKind.ES2020,
      Node16: ts.ModuleKind.Node16,
      NodeNext: ts.ModuleKind.NodeNext,
      Preserve: ts.ModuleKind.Preserve,
    }, "module") ?? ts.ModuleKind.CommonJS,

    moduleResolution: enumValue(requestedOptions.moduleResolution, {
      Classic: ts.ModuleResolutionKind.Classic,
      Node10: ts.ModuleResolutionKind.Node10,
      Node16: ts.ModuleResolutionKind.Node16,
      NodeNext: ts.ModuleResolutionKind.NodeNext,
      Bundler: ts.ModuleResolutionKind.Bundler,
    }, "moduleResolution") ?? ts.ModuleResolutionKind.Node10,

    strict: requestedOptions.strict ?? true,
    skipLibCheck: requestedOptions.skipLibCheck ?? true,
    noEmit: requestedOptions.noEmit ?? true,
  };

  if (requestedOptions.baseUrl !== undefined) {
    const base = requestedOptions.baseUrl;
    const normalizedBase = base.replace(/\\/g, "/");
    const isWindowsAbsolute = /^[A-Za-z]:/.test(normalizedBase);

    if (
      path.posix.isAbsolute(normalizedBase) ||
      isWindowsAbsolute ||
      normalizedBase.includes("\0") ||
      normalizedBase.split("/").includes("..")
    ) {
      throw new Error("compiler_options.baseUrl must be a safe relative path");
    }
    options.baseUrl = path.posix.resolve(root, normalizedBase);
  }

  if (requestedOptions.paths !== undefined) {
    options.paths = requestedOptions.paths;
    if (options.baseUrl === undefined) {
      options.baseUrl = root;
    }
  }

  const host = ts.createCompilerHost(options);
  const originalGetSourceFile = host.getSourceFile.bind(host);
  const originalFileExists = host.fileExists.bind(host);
  const originalReadFile = host.readFile.bind(host);
  const originalDirectoryExists = host.directoryExists
    ? host.directoryExists.bind(host)
    : () => false;

  // Only TypeScript's own standard library may be read from disk.
  // Project and dependency files must come from the explicit Git inputs.
  const compilerLibDir = path.resolve(
    path.dirname(ts.getDefaultLibFilePath(options))
  );

  function isCompilerLibFile(name) {
    const absolute = path.resolve(name);
    const relative = path.relative(compilerLibDir, absolute);
    return relative !== "" &&
      !relative.startsWith(".." + path.sep) &&
      relative !== ".." &&
      !path.isAbsolute(relative);
  }

  function normalizeVirtual(name) {
    return path.posix.normalize(name);
  }

  function isVirtualDirectory(name) {
    const directory = normalizeVirtual(name).replace(/\/$/, "");
    const prefix = directory + "/";
    for (const file of compilerFiles.keys()) {
      if (file.startsWith(prefix)) return true;
    }
    return false;
  }

  host.getCurrentDirectory = () => root;
  host.fileExists = (name) => {
    const normalized = normalizeVirtual(name);
    if (compilerFiles.has(normalized)) return true;
    return isCompilerLibFile(name) && originalFileExists(name);
  };

  host.readFile = (name) => {
    const normalized = normalizeVirtual(name);
    if (compilerFiles.has(normalized)) return compilerFiles.get(normalized);
    return isCompilerLibFile(name) ? originalReadFile(name) : undefined;
  };

  host.getSourceFile = (name, languageVersion, ...rest) => {
    const normalized = normalizeVirtual(name);
    if (compilerFiles.has(normalized)) {
      return ts.createSourceFile(
        normalized,
        compilerFiles.get(normalized),
        languageVersion,
        true
      );
    }
    if (isCompilerLibFile(name)) {
      return originalGetSourceFile(name, languageVersion, ...rest);
    }
    return undefined;
  };

  host.directoryExists = (name) => {
    if (isVirtualDirectory(name)) return true;
    const absolute = path.resolve(name);
    const relative = path.relative(compilerLibDir, absolute);
    return (
      (relative === "" ||
        (!relative.startsWith(".." + path.sep) &&
          relative !== ".." &&
          !path.isAbsolute(relative))) &&
      originalDirectoryExists(name)
    );
  };

  host.getDirectories = (name) => {
    const directory = normalizeVirtual(name).replace(/\/$/, "");
    const prefix = directory + "/";
    const children = new Set();

    for (const file of compilerFiles.keys()) {
      if (!file.startsWith(prefix)) continue;
      const remainder = file.slice(prefix.length);
      const child = remainder.split("/")[0];
      if (child && remainder.includes("/")) {
        children.add(path.posix.join(directory, child));
      }
    }

    return [...children];
  };

  host.realpath = (name) => {
    const normalized = normalizeVirtual(name);

    // Solo canonicalizar rutas pertenecientes al filesystem virtual ARE.
    // Las rutas externas no deben convertirse en rutas virtuales.
    if (
      normalized === root ||
      normalized.startsWith(root + "/")
    ) {
      return normalized;
    }

    // La biblioteca estándar de TypeScript es la única ruta física permitida.
    if (isCompilerLibFile(name)) {
      return path.resolve(name);
    }

    // Conservar intacta cualquier ruta ajena al entorno permitido.
    return name;
  };

  // paths aliases and relative imports are resolved by TypeScript itself,
  // but only against the isolated virtual host.
  function resolveVirtualModule(moduleName, containingFile) {
    const result = ts.resolveModuleName(
      moduleName,
      containingFile,
      options,
      host
    ).resolvedModule;

    if (!result) return null;

    const normalized = normalizeVirtual(result.resolvedFileName);

    // A module is internal only if its bytes were explicitly supplied.
    if (!compilerFiles.has(normalized)) return null;

    return normalized;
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
      const resolved = resolveVirtualModule(moduleName, containingFile);
      if (!resolved) return undefined;

      return {
        resolvedFileName: resolved,
        extension: extensionOf(resolved),
        isExternalLibraryImport: false,
      };
    });

  const rootNames = [...compilerFiles.keys()];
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

  function hasExportModifier(declaration) {
    let current = declaration;
    while (current && !ts.isSourceFile(current)) {
      if (
        current !== declaration &&
        (ts.isClassLike(current) || ts.isModuleDeclaration(current))
      ) return false;
      if (
        current.modifiers &&
        current.modifiers.some(
          (modifier) => modifier.kind === ts.SyntaxKind.ExportKeyword
        )
      ) return true;
      current = current.parent;
    }
    return false;
  }

  function resolveAliasedSymbol(symbol) {
    const visited = new Set();
    let current = symbol;

    while (
      current &&
      (current.flags & ts.SymbolFlags.Alias) &&
      !visited.has(current)
    ) {
      visited.add(current);
      let next;
      try {
        next = checker.getAliasedSymbol(current);
      } catch (_) {
        return null;
      }
      if (!next || next === current) return null;
      current = next;
    }

    return current || null;
  }

  function sameResolvedSymbol(left, right) {
    const resolvedLeft = resolveAliasedSymbol(left);
    const resolvedRight = resolveAliasedSymbol(right);
    return Boolean(
      resolvedLeft &&
      resolvedRight &&
      resolvedLeft === resolvedRight
    );
  }

  function exportKindFor(
    sourceFile,
    declaration,
    exportedName,
    targetSymbol
  ) {
    if (
      declaration.getSourceFile() === sourceFile &&
      hasExportModifier(declaration)
    ) {
      return "DIRECT_EXPORT";
    }

    let explicitMatch = false;
    let starMatch = false;

    for (const statement of sourceFile.statements) {
      if (
        !ts.isExportDeclaration(statement) ||
        !statement.moduleSpecifier
      ) {
        continue;
      }

      if (
        statement.exportClause &&
        ts.isNamedExports(statement.exportClause)
      ) {
        for (const element of statement.exportClause.elements) {
          if (element.name.text !== exportedName) continue;

          let bindingSymbol = null;
          try {
            bindingSymbol = checker.getSymbolAtLocation(element.name);
          } catch (_) {
            bindingSymbol = null;
          }

          if (sameResolvedSymbol(bindingSymbol, targetSymbol)) {
            explicitMatch = true;
          }
        }
        continue;
      }

      if (!statement.exportClause) {
        let moduleSymbol = null;
        try {
          moduleSymbol = checker.getSymbolAtLocation(
            statement.moduleSpecifier
          );
        } catch (_) {
          moduleSymbol = null;
        }

        if (!moduleSymbol) continue;

        let moduleExports;
        try {
          moduleExports = checker.getExportsOfModule(moduleSymbol);
        } catch (_) {
          continue;
        }

        for (const moduleExport of moduleExports) {
          if (moduleExport.getName() !== exportedName) continue;

          if (sameResolvedSymbol(moduleExport, targetSymbol)) {
            starMatch = true;
          }
        }
      }
    }

    if (explicitMatch) return "RE_EXPORT";
    if (starMatch) return "STAR_RE_EXPORT";
    return "UNKNOWN";
  }

  function collectModuleExports(sourceFile) {
    const exports = [];
    let exportResolution = "RESOLVED";

    // An export declaration whose module cannot be resolved makes the
    // export surface incomplete, even when TypeScript exposes no symbols.
    for (const statement of sourceFile.statements) {
      if (
        ts.isExportDeclaration(statement) &&
        statement.moduleSpecifier
      ) {
        const moduleName = statement.moduleSpecifier.text;
        const resolved = resolveVirtualModule(
          moduleName,
          sourceFile.fileName
        );

        if (!resolved) {
          exportResolution = "PARTIAL";
        }
      }
    }

    if (!sourceFile.symbol) {
      return {
        exports,
        export_resolution: exportResolution === "PARTIAL"
          ? "PARTIAL"
          : sourceFile.externalModuleIndicator
            ? "UNKNOWN"
            : "RESOLVED",
      };
    }

    let exportedSymbols;
    try {
      exportedSymbols = checker.getExportsOfModule(sourceFile.symbol);
    } catch (_) {
      return {
        exports,
        export_resolution: exportResolution === "PARTIAL"
          ? "PARTIAL"
          : "UNKNOWN",
      };
    }

    for (const exportedSymbol of exportedSymbols) {
      const exportedName = exportedSymbol.getName();
      let targetSymbol = exportedSymbol;

      if (exportedSymbol.flags & ts.SymbolFlags.Alias) {
        try {
          targetSymbol = checker.getAliasedSymbol(exportedSymbol);
        } catch (_) {
          exports.push({
            exported_name: exportedName,
            export_kind: "UNKNOWN",
            target_declaration_id: null,
            target_symbol_id: null,
            resolution: "UNKNOWN",
          });
          exportResolution = "PARTIAL";
          continue;
        }
      }

      const seenDeclarationIds = new Set();
      const targetDeclarations = [];

      for (const rawDeclaration of targetSymbol.declarations || []) {
        const declaration = canonicalDeclaration(rawDeclaration);
        const declarationId = declarationIdentity(declaration).declaration_id;

        if (seenDeclarationIds.has(declarationId)) continue;
        seenDeclarationIds.add(declarationId);
        targetDeclarations.push(declaration);
      }

      if (!targetDeclarations.length) {
        exports.push({
          exported_name: exportedName,
          export_kind: "UNKNOWN",
          target_declaration_id: null,
          target_symbol_id: symbolIdFor(targetSymbol),
          resolution: "UNKNOWN",
        });
        exportResolution = "PARTIAL";
        continue;
      }

      for (const declaration of targetDeclarations) {
        const targetFile = path.posix.normalize(
          declaration.getSourceFile().fileName
        );
        const inSelectedProject = selectedPaths.has(targetFile);
        const identity = inSelectedProject
          ? declarationIdentity(declaration)
          : null;

        exports.push({
          exported_name: exportedName,
          export_kind: exportKindFor(
            sourceFile,
            declaration,
            exportedName,
            targetSymbol
          ),
          target_declaration_id: identity
            ? identity.declaration_id
            : null,
          target_symbol_id: symbolIdFor(targetSymbol),
          resolution: inSelectedProject
            ? "RESOLVED"
            : "TARGET_NOT_IN_PROJECT",
        });
      }
    }

    return { exports, export_resolution: exportResolution };
  }


  const output = {
    schema: "ARE_TYPESCRIPT_PROJECT_0.3",
    parser: "typescript.compiler-api",
    parser_version: ts.version,
    files: [],
    diagnostics: [],
  };

  for (const sourceFile of program.getSourceFiles()) {
    if (!selectedPaths.has(path.posix.normalize(sourceFile.fileName))) continue;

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
        const resolved = resolveVirtualModule(
          moduleName,
          sourceFile.fileName
        );

        const importedNames = [];
        const importModes = [];

        if (clause) {
          if (clause.name) {
            importedNames.push({
              imported: "default",
              alias: clause.name.text,
              mode: clause.isTypeOnly ? "TYPE_ONLY" : "RUNTIME",
            });
            importModes.push(
              clause.isTypeOnly ? "TYPE_ONLY" : "RUNTIME"
            );
          }

          if (clause.namedBindings &&
              ts.isNamespaceImport(clause.namedBindings)) {
            importedNames.push({
              imported: "*",
              alias: clause.namedBindings.name.text,
              mode: clause.isTypeOnly ? "TYPE_ONLY" : "RUNTIME",
            });
            importModes.push(
              clause.isTypeOnly ? "TYPE_ONLY" : "RUNTIME"
            );
          }

          if (clause.namedBindings &&
              ts.isNamedImports(clause.namedBindings)) {
            for (const element of clause.namedBindings.elements) {
              const mode = clause.isTypeOnly || element.isTypeOnly
                ? "TYPE_ONLY"
                : "RUNTIME";

              importedNames.push({
                imported: element.propertyName
                  ? element.propertyName.text
                  : element.name.text,
                alias: element.name.text,
                mode,
              });
              importModes.push(mode);
            }
          }
        }

        const importForm = !clause
          ? "SIDE_EFFECT"
          : clause.name
            ? (
                clause.namedBindings &&
                ts.isNamedImports(clause.namedBindings)
                  ? "DEFAULT_NAMED"
                  : clause.namedBindings &&
                    ts.isNamespaceImport(clause.namedBindings)
                    ? "DEFAULT_NAMESPACE"
                    : "DEFAULT"
              )
            : clause.namedBindings &&
              ts.isNamespaceImport(clause.namedBindings)
              ? "NAMESPACE"
              : "NAMED";

        const uniqueModes = [...new Set(importModes)];
        const importMode = uniqueModes.length === 0
          ? "RUNTIME"
          : uniqueModes.length === 1
            ? uniqueModes[0]
            : "MIXED";

        imports.push({
          module: moduleName,
          resolved_path: resolved
            ? path.posix.relative(root, resolved)
            : null,
          external_or_unresolved: !resolved,
          line: sourceFile.getLineAndCharacterOfPosition(
            node.getStart(sourceFile)
          ).line + 1,
          import_form: importForm,
          import_mode: importMode,
          imported_names: importedNames,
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

    const moduleExports = collectModuleExports(sourceFile);

    output.files.push({
      path: path.posix.relative(root, sourceFile.fileName),
      symbols: declarations,
      exports: moduleExports.exports,
      export_resolution: moduleExports.export_resolution,
      imports,
      calls,
      parse_diagnostics: sourceFile.parseDiagnostics.map((d) => ({
        code: d.code,
        message: ts.flattenDiagnosticMessageText(d.messageText, "\n"),
      })),
    });
  }

  output.diagnostics = ts.getPreEmitDiagnostics(program)
    .filter((d) => d.file && selectedPaths.has(path.posix.normalize(d.file.fileName)))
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
