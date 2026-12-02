"use strict";

const fs = require("fs");
const path = require("path");

function main() {
  const tsPath = process.argv[2];

  if (!tsPath) {
    throw new Error("Missing TypeScript compiler path");
  }

  const ts = require(tsPath);
  const input = JSON.parse(fs.readFileSync(0, "utf8"));

  const fileName = path.resolve(
    "/are-virtual",
    input.path.replace(/^\/+/, "")
  );

  const source = input.source;
  const options = {
    target: ts.ScriptTarget.Latest,
    module: ts.ModuleKind.CommonJS,
    strict: true,
    noResolve: true,
    skipLibCheck: true,
    noLib: true,
  };

  const host = ts.createCompilerHost(options);
  const originalGetSourceFile = host.getSourceFile.bind(host);
  const originalFileExists = host.fileExists.bind(host);
  const originalReadFile = host.readFile.bind(host);

  host.getSourceFile = (name, languageVersion, ...rest) => {
    if (path.resolve(name) === fileName) {
      return ts.createSourceFile(
        fileName,
        source,
        languageVersion,
        true,
        ts.ScriptKind.TS
      );
    }
    return originalGetSourceFile(name, languageVersion, ...rest);
  };

  host.fileExists = (name) =>
    path.resolve(name) === fileName || originalFileExists(name);

  host.readFile = (name) =>
    path.resolve(name) === fileName ? source : originalReadFile(name);

  const program = ts.createProgram({
    rootNames: [fileName],
    options,
    host,
  });

  const sourceFile = program.getSourceFile(fileName);

  if (!sourceFile) {
    throw new Error("TypeScript source file could not be created");
  }

  const checker = program.getTypeChecker();

  const symbols = [];
  const imports = [];
  const calls = [];
  const diagnostics = [];

  const declarationKinds = new Map([
    [ts.SyntaxKind.FunctionDeclaration, "function"],
    [ts.SyntaxKind.ClassDeclaration, "class"],
    [ts.SyntaxKind.InterfaceDeclaration, "interface"],
    [ts.SyntaxKind.TypeAliasDeclaration, "type"],
    [ts.SyntaxKind.EnumDeclaration, "enum"],
    [ts.SyntaxKind.MethodDeclaration, "method"],
    [ts.SyntaxKind.PropertyDeclaration, "property"],
    [ts.SyntaxKind.Constructor, "constructor"],
    [ts.SyntaxKind.GetAccessor, "getter"],
    [ts.SyntaxKind.SetAccessor, "setter"],
    [ts.SyntaxKind.VariableDeclaration, "variable"],
    [ts.SyntaxKind.ModuleDeclaration, "module"],
  ]);

  function getName(node) {
    if (!node.name) return null;

    if (ts.isIdentifier(node.name) || ts.isPrivateIdentifier(node.name)) {
      return node.name.text;
    }

    if (ts.isStringLiteral(node.name) || ts.isNumericLiteral(node.name)) {
      return node.name.text;
    }

    return null;
  }

  function hasExportModifier(node) {
    const modifiers = ts.canHaveModifiers(node)
      ? ts.getModifiers(node) || []
      : [];

    return modifiers.some(
      (modifier) => modifier.kind === ts.SyntaxKind.ExportKeyword
    );
  }

  function isExported(node) {
    let current = node;

    while (current && current !== sourceFile) {
      if (hasExportModifier(current)) return true;

      if (ts.isVariableDeclaration(current)) {
        current = current.parent;
        continue;
      }

      if (ts.isVariableDeclarationList(current)) {
        current = current.parent;
        continue;
      }

      if (ts.isVariableStatement(current)) {
        if (hasExportModifier(current)) return true;
      }

      current = current.parent;
    }

    return false;
  }

  function qualifiedName(node, name) {
    const parts = [name];
    let current = node.parent;

    while (current && current !== sourceFile) {
      if (
        ts.isClassDeclaration(current) ||
        ts.isInterfaceDeclaration(current) ||
        ts.isModuleDeclaration(current) ||
        ts.isEnumDeclaration(current) ||
        ts.isFunctionDeclaration(current)
      ) {
        const parentName = getName(current);
        if (parentName) parts.unshift(parentName);
      }

      current = current.parent;
    }

    return parts.join(".");
  }

  function signature(node) {
    if (ts.isFunctionDeclaration(node) ||
        ts.isMethodDeclaration(node) ||
        ts.isConstructorDeclaration(node) ||
        ts.isGetAccessorDeclaration(node) ||
        ts.isSetAccessorDeclaration(node)) {
      return node.getText(sourceFile).split("{")[0].trim();
    }

    if (ts.isVariableDeclaration(node) && node.initializer) {
      if (
        ts.isArrowFunction(node.initializer) ||
        ts.isFunctionExpression(node.initializer)
      ) {
        return node.initializer.getText(sourceFile).split("{")[0].trim();
      }
    }

    if (ts.isTypeAliasDeclaration(node)) {
      return node.getText(sourceFile).split("=")[0].trim();
    }

    return "";
  }

  function addDeclaration(node) {
    const kind = declarationKinds.get(node.kind);
    if (!kind) return;

    const name = getName(node);
    if (!name) return;

    const qualified = qualifiedName(node, name);
    const symbol = node.name
      ? checker.getSymbolAtLocation(node.name)
      : undefined;

    let actualKind = kind;

    if (
      kind === "variable" &&
      node.initializer &&
      (ts.isArrowFunction(node.initializer) ||
       ts.isFunctionExpression(node.initializer))
    ) {
      actualKind = "function_variable";
    }

    const exported = isExported(node);

    symbols.push({
      name,
      qualified_name: qualified,
      kind: actualKind,
      path: input.path,
      line_start: sourceFile.getLineAndCharacterOfPosition(
        node.getStart(sourceFile)
      ).line + 1,
      line_end: sourceFile.getLineAndCharacterOfPosition(
        node.end
      ).line + 1,
      signature: signature(node),
      exported,
      semantic_symbol: symbol
        ? checker.getFullyQualifiedName(symbol)
        : null,
    });
  }

  function visit(node) {
    addDeclaration(node);

    if (ts.isImportDeclaration(node)) {
      const clause = node.importClause;
      const moduleName = ts.isStringLiteral(node.moduleSpecifier)
        ? node.moduleSpecifier.text
        : "";

      if (clause) {
        if (clause.name) {
          imports.push({
            module: moduleName,
            imported_name: "default",
            alias: clause.name.text,
            line: sourceFile.getLineAndCharacterOfPosition(
              node.getStart(sourceFile)
            ).line + 1,
            import_kind: "default",
          });
        }

        if (clause.namedBindings) {
          if (ts.isNamespaceImport(clause.namedBindings)) {
            imports.push({
              module: moduleName,
              imported_name: "*",
              alias: clause.namedBindings.name.text,
              line: sourceFile.getLineAndCharacterOfPosition(
                node.getStart(sourceFile)
              ).line + 1,
              import_kind: "namespace",
            });
          } else {
            for (const element of clause.namedBindings.elements) {
              imports.push({
                module: moduleName,
                imported_name: element.propertyName
                  ? element.propertyName.text
                  : element.name.text,
                alias: element.name.text,
                line: sourceFile.getLineAndCharacterOfPosition(
                  node.getStart(sourceFile)
                ).line + 1,
                import_kind: "named",
              });
            }
          }
        }
      }
    }

    if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
      const target = checker.getSymbolAtLocation(node.expression);

      calls.push({
        caller: "<module>",
        callee: node.expression.getText(sourceFile),
        resolved_symbol: target
          ? checker.getFullyQualifiedName(target)
          : null,
        line: sourceFile.getLineAndCharacterOfPosition(
          node.getStart(sourceFile)
        ).line + 1,
        column: sourceFile.getLineAndCharacterOfPosition(
          node.getStart(sourceFile)
        ).character,
        call_kind: ts.isNewExpression(node) ? "new" : "call",
      });
    }

    ts.forEachChild(node, visit);
  }

  visit(sourceFile);

  for (const diagnostic of sourceFile.parseDiagnostics) {
    const position = diagnostic.start || 0;
    const location = sourceFile.getLineAndCharacterOfPosition(position);

    diagnostics.push({
      category: "syntax",
      code: diagnostic.code,
      message: ts.flattenDiagnosticMessageText(
        diagnostic.messageText,
        "\n"
      ),
      line: location.line + 1,
      column: location.character,
    });
  }

  process.stdout.write(JSON.stringify({
    parser: "typescript.compiler-api",
    parser_version: ts.version,
    symbols,
    imports,
    calls,
    diagnostics,
  }));
}

try {
  main();
} catch (error) {
  process.stderr.write(String(error.stack || error));
  process.exit(1);
}
