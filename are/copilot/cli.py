from __future__ import annotations

import argparse
import uuid

from .config import CopilotConfig
from .runtime import CopilotRuntime
from .tools import AREReadOnlyTools
from ..continuity import ContinuityStore


def add_parser(subparsers):
    """Registra Copilot dentro de una CLI anfitriona."""
    parser = subparsers.add_parser(
        "copilot",
        help="Copiloto ARKI: conversación y delegación técnica",
    )
    commands = parser.add_subparsers(
        dest="copilot_command",
        required=True,
    )

    chat = commands.add_parser(
        "chat",
        help="Conversar con Gemma 4 E2B",
    )
    chat.add_argument("--message", required=True)
    chat.add_argument("--conversation-id")

    code = commands.add_parser(
        "code",
        help="Delegar una tarea al Gemma 4 12B Coder",
    )
    code.add_argument("--task", required=True)
    code.add_argument("--conversation-id")

    return parser


def run(args) -> int:
    """Ejecuta el runtime canónico del Copiloto."""
    config = CopilotConfig.from_env()
    store = ContinuityStore(config.database)

    projects = {
        project["project_id"]
        for project in store.list_projects()
    }

    if "are-copilot" not in projects:
        store.create_project("ARE Copilot", "are-copilot")

    conversation_id = (
        args.conversation_id or str(uuid.uuid4())
    )

    known = store.conversation_exists(
        "are-copilot",
        conversation_id,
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

    if args.copilot_command == "chat":
        result = runtime.chat(conversation_id, args.message)
    elif args.copilot_command == "code":
        result = runtime.code_task(conversation_id, args.task)
    else:
        raise ValueError(
            f"Unsupported Copilot command: {args.copilot_command}"
        )

    print("CONVERSATION_ID:", conversation_id)
    print(
        "EXECUTION_STATUS:",
        result.get("execution_status", "NOT_APPLICABLE"),
    )
    print(
        "TOOL_CALLS_ATTEMPTED:",
        result.get("tool_calls_attempted", 0),
    )
    print(result["answer"])

    return 0


def main(argv=None) -> int:
    """Conserva la CLI independiente are-copilot."""
    parser = argparse.ArgumentParser(
        prog="are-copilot",
        description="ARE Copilot — Gemma 4 via llama.cpp",
    )
    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    chat = commands.add_parser("chat")
    chat.add_argument("--message", required=True)
    chat.add_argument("--conversation-id")

    code = commands.add_parser("code")
    code.add_argument("--task", required=True)
    code.add_argument("--conversation-id")

    args = parser.parse_args(argv)
    args.copilot_command = args.command
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
