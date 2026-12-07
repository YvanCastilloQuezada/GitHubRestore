from __future__ import annotations

import argparse
import uuid

from .config import CopilotConfig
from .runtime import CopilotRuntime
from .tools import AREReadOnlyTools
from ..continuity import ContinuityStore


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="are-copilot",
        description="ARE Copilot — Gemma 4 via llama.cpp",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    chat = sub.add_parser("chat", help="Conversar con Gemma 4 E2B")
    chat.add_argument("--message", required=True)
    chat.add_argument("--conversation-id")

    code = sub.add_parser(
        "code",
        help="Delegar una tarea al Gemma 4 12B Coder",
    )
    code.add_argument("--task", required=True)
    code.add_argument("--conversation-id")

    args = parser.parse_args()
    config = CopilotConfig.from_env()

    store = ContinuityStore(config.database)

    projects = {
        project["project_id"] for project in store.list_projects()
    }
    if "are-copilot" not in projects:
        store.create_project("ARE Copilot", "are-copilot")

    conversation_id = args.conversation_id or str(uuid.uuid4())

    known = store.conversation_exists(
        "are-copilot", conversation_id
    )

    if not known:
        store.start_conversation(
            "are-copilot",
            model="gemma4-e2b+gemma4-12b-coder",
            metadata={
                "runtime": "llama.cpp",
                "component": "are.copilot",
                "tools": "read_only",
            },
            conversation_id=conversation_id,
        )

    read_only_tools = AREReadOnlyTools(
        list(config.authorized_roots)
    )

    runtime = CopilotRuntime(
        config,
        store,
        read_only_tools=read_only_tools,
    )

    if args.command == "chat":
        result = runtime.chat(conversation_id, args.message)
    else:
        result = runtime.code_task(conversation_id, args.task)

    print("CONVERSATION_ID:", conversation_id)
    print("EXECUTION_STATUS:", result.get("execution_status", "NOT_APPLICABLE"))
    print("TOOL_CALLS_EXECUTED:", result.get("tool_calls_executed", 0))
    print(result["answer"])

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
