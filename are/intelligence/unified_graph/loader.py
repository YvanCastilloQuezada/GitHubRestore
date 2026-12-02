from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..mo12i.util import sha256_file


class GraphLoadError(ValueError):
    pass


def load_graph(path: Path) -> tuple[dict[str, Any], str]:
    path = path.expanduser().resolve()

    try:
        digest = sha256_file(path)
        with path.open("r", encoding="utf-8") as stream:
            graph = json.load(stream)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise GraphLoadError(str(exc)) from exc

    if not isinstance(graph, dict):
        raise GraphLoadError("Graph root must be a JSON object")

    return graph, digest
