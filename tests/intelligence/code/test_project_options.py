import os
import subprocess
from pathlib import Path

import pytest

from are.intelligence.code.git_reader import GitObjectReader
from are.intelligence.code.project import (
    ProjectAnalysisError,
    analyze_typescript_project,
)


COMPILER = os.environ.get("ARE_TYPESCRIPT_PATH")

if not COMPILER:
    candidate = Path(
        "/home/arki/ARKI/canonical/sicl-web/node_modules/typescript"
    )
    if candidate.exists():
        COMPILER = str(candidate)


@pytest.fixture
def options_repo(tmp_path):
    repo = tmp_path / "options-project"
    repo.mkdir()

    def git(*args):
        subprocess.run(
            ["git", "-C", str(repo), *args],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

    git("init", "-b", "main")
    git("config", "user.email", "are-test@example.invalid")
    git("config", "user.name", "ARE Test")

    (repo / "main.ts").write_text(
        "export function run() { return 1; }\n",
        encoding="utf-8",
    )

    (repo / "src").mkdir()
    (repo / "src" / "kernel.ts").write_text(
        "export function kernel() { return 2; }\n",
        encoding="utf-8",
    )

    git("add", ".")
    git("commit", "-m", "compiler options fixture")

    return repo


def analyze(options_repo, compiler_options):
    return analyze_typescript_project(
        GitObjectReader(options_repo),
        "HEAD",
        ["main.ts"],
        compiler_options=compiler_options,
    )


@pytest.mark.parametrize(
    "options",
    [
        {"strict": "true"},
        {"skipLibCheck": 1},
        {"noEmit": None},
        {"target": ""},
        {"module": 123},
        {"moduleResolution": False},
        {"unknownOption": True},
        {"paths": []},
        {"paths": {"@core/*": "src/*"}},
        {"paths": {"@core/*": []}},
        {"paths": {"@core/*": [""]}},
        {"paths": {"@core/*": ["../outside/*"]}},
        {"paths": {"@core/*": ["src/../../outside/*"]}},
        {"paths": {"@core/*": ["/etc/*"]}},
        {"paths": {"@core/*": [r"C:\outside\*"]}},
        {"paths": {"@core/*": ["src/\x00kernel"]}},
        {"baseUrl": ""},
        {"baseUrl": "../outside"},
        {"baseUrl": "src/../../outside"},
        {"baseUrl": "/etc"},
        {"baseUrl": r"C:\outside"},
        {"baseUrl": "src/\x00outside"},
    ],
)
def test_rejects_invalid_compiler_options_before_invoking_typescript(
    options_repo,
    options,
):
    with pytest.raises(ProjectAnalysisError):
        analyze(options_repo, options)


@pytest.mark.parametrize(
    "options",
    [
        {"baseUrl": "."},
        {"baseUrl": "src"},
        {"paths": {"@core/*": ["src/*"]}},
        {
            "baseUrl": ".",
            "paths": {"@core/*": ["src/*"]},
        },
    ],
)
@pytest.mark.skipif(not COMPILER, reason="TypeScript compiler not configured")
def test_accepts_safe_relative_compiler_paths(options_repo, options):
    result = analyze_typescript_project(
        GitObjectReader(options_repo),
        "HEAD",
        ["main.ts", "src/kernel.ts"],
        COMPILER,
        compiler_options=options,
    )

    assert result["production_readiness"] == "NO_GREEN"


@pytest.mark.parametrize(
    "options",
    [
        {"target": "NOT_A_TYPESCRIPT_TARGET"},
        {"target": "constructor"},
        {"target": "toString"},
        {"module": "NOT_A_TYPESCRIPT_MODULE"},
        {"module": "constructor"},
        {"module": "toString"},
        {"moduleResolution": "NOT_A_RESOLUTION_MODE"},
        {"moduleResolution": "constructor"},
        {"moduleResolution": "toString"},
    ],
)
@pytest.mark.skipif(not COMPILER, reason="TypeScript compiler not configured")
def test_adapter_rejects_invalid_or_inherited_enum_values(
    options_repo,
    options,
):
    with pytest.raises(ProjectAnalysisError):
        analyze_typescript_project(
            GitObjectReader(options_repo),
            "HEAD",
            ["main.ts"],
            COMPILER,
            compiler_options=options,
        )


@pytest.mark.parametrize(
    "module_name,compiler_options",
    [
        (
            "ghost/kernel",
            {"baseUrl": "."},
        ),
        (
            "@ghost/kernel",
            {"paths": {"@ghost/*": ["ghost/*"]}},
        ),
    ],
)
@pytest.mark.skipif(not COMPILER, reason="TypeScript compiler not configured")
def test_baseurl_and_paths_cannot_resolve_uncommitted_physical_files(
    options_repo,
    module_name,
    compiler_options,
):
    main = options_repo / "main.ts"
    main.write_text(
        f'import {{ hidden }} from "{module_name}";\n'
        "export function run() { return hidden(); }\n",
        encoding="utf-8",
    )

    subprocess.run(
        ["git", "-C", str(options_repo), "add", "main.ts"],
        check=True,
    )
    subprocess.run(
        [
            "git", "-C", str(options_repo),
            "commit", "-m", "commit unresolved module reference",
        ],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # This module exists physically but is absent from the Git revision.
    ghost = options_repo / "ghost"
    ghost.mkdir()
    (ghost / "kernel.ts").write_text(
        "export function hidden() { return 999; }\n",
        encoding="utf-8",
    )

    result = analyze_typescript_project(
        GitObjectReader(options_repo),
        "HEAD",
        ["main.ts"],
        COMPILER,
        compiler_options=compiler_options,
    )

    imported = result["files"][0]["imports"][0]

    assert imported["resolved_path"] is None
    assert imported["external_or_unresolved"] is True

    summary = result["dependency_summary"]
    assert summary["internal_imports_resolved"] == 0
    assert summary["external_or_unresolved_imports"] == 1
