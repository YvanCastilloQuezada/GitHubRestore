# ARE F1.11 — Structural module and dependency analysis

## Purpose
Move ARE from flat path/hash comparison toward a module-level view: identify likely module roots, assign inventory entries to modules, and represent dependency evidence without selecting a winner.

## Rules
- Recognized package/build manifest files are **root evidence**: package.json, pyproject.toml, Cargo.toml, go.mod, CMakeLists.txt, pom.xml, build.gradle, composer.json.
- Files inside recognized roots are assigned to the nearest root within their source inventory.
- Files without a manifest are grouped by a shallow path heuristic and labeled HEURISTIC, never as confirmed modules.
- Import target extraction is conservative and language-agnostic; it is not a compiler, resolver, or proof of a dependency.
- Dependency edges are HEURISTIC; unresolved/ambiguous targets are reported, not guessed.
- Cycle output is a preliminary graph warning, not proof of a runtime cycle.
- No source is promoted as canonical or consolidated automatically.

## Input limitation
Current ARE CSV intake carries inventory metadata, not file bodies. The analysis API accepts optional source text separately. Therefore, the present branch can infer module boundaries from manifest paths but cannot yet build a complete import graph from source snapshots. A future acquisition phase must safely extract file contents into a controlled evidence bundle before dependency resolution can be comprehensive.

## API
- `inferModuleRoots(records)`
- `assignModules(records)`
- `extractImportTargets(text)`
- `buildDependencyGraph(modules, sourceTexts)`

## Tests
Synthetic Node tests cover manifest-backed roots, heuristic grouping, import target extraction, and a simple dependency edge. They are authored but not locally executed in this environment; CI is the execution authority.
