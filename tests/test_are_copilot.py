from unittest.mock import Mock
from are.copilot.config import CopilotConfig
from are.copilot.runtime import CopilotRuntime

class FakeStore:
    def __init__(self): self.rows = []
    def events(self, project_id, limit=100): return list(self.rows)[-limit:]
    def conversation_events(self, project_id, conversation_id, *, limit=100):
        rows = [
            row for row in self.rows
            if row.get("project_id") == project_id
            and row.get("conversation_id") == conversation_id
        ]
        return rows[-limit:]

    def verified_conversation_events(self, project_id, conversation_id, *, limit=40):
        rows = [
            row for row in self.rows
            if row.get("project_id") == project_id
            and row.get("conversation_id") == conversation_id
        ]
        events = rows[-limit:]
        events_total = len(rows)
        events_returned = len(events)
        events_truncated = events_total > events_returned

        project_events = [
            row for row in self.rows
            if row.get("project_id") == project_id
        ]

        return {
            "verification": {
                "project_id": project_id,
                "events_checked": len(project_events),
                "status": "VALID",
            },
            "events": events,
            "events_total": events_total,
            "events_returned": events_returned,
            "events_truncated": events_truncated,
            "recovery_status": (
                "PARTIAL" if events_truncated else "VERIFIED"
            ),
            "snapshot_consistent": True,
        }

    def record(self, project_id, event_type, payload, **kwargs):
        self.rows.append({"project_id": project_id, "event_type": event_type,
                          "payload": payload, **kwargs, "sequence": len(self.rows)+1})


def test_chat_persists_user_and_assistant_messages():
    store = FakeStore()
    runtime = CopilotRuntime(CopilotConfig(), store)
    runtime.conversation_model.chat = Mock(return_value="Respuesta E2B")
    result = runtime.chat("conv-1", "Hola")
    assert result["answer"] == "Respuesta E2B"
    assert [r["payload"]["role"] for r in store.rows] == ["user", "assistant"]
    assert runtime.conversation_model.chat.call_args.args[0][-1]["content"] == "Hola"


def test_chat_recovers_history_from_continuity():
    store = FakeStore()
    runtime = CopilotRuntime(CopilotConfig(), store)
    runtime.conversation_model.chat = Mock(return_value="Segunda respuesta")
    runtime._record("conv-2", "user", "Primera pregunta", "e2b")
    runtime._record("conv-2", "assistant", "Primera respuesta", "e2b")
    runtime.chat("conv-2", "Segunda pregunta")
    messages = runtime.conversation_model.chat.call_args.args[0]
    assert messages[-2]["content"] == "Primera respuesta"
    assert messages[-1]["content"] == "Segunda pregunta"


def test_code_task_delegates_to_coder_and_marks_not_executed():
    store = FakeStore()
    runtime = CopilotRuntime(CopilotConfig(), store)
    runtime.coder_model.chat = Mock(return_value="Propuesta de parche")
    runtime.conversation_model.chat = Mock(
        side_effect=["Brief E2B", "Síntesis E2B"]
    )
    result = runtime.code_task("conv-3", "Corrige el parser")
    assert result["preanalysis"] == "Brief E2B"
    assert result["technical_result"] == "Propuesta de parche"
    assert result["answer"] == "Síntesis E2B"
    assert result["execution_status"] == "NOT_EXECUTED"

    assert runtime.conversation_model.chat.call_count == 2
    runtime.coder_model.chat.assert_called_once()

    preanalysis_messages = runtime.conversation_model.chat.call_args_list[0].args[0]
    synthesis_messages = runtime.conversation_model.chat.call_args_list[1].args[0]
    coder_messages = runtime.coder_model.chat.call_args.args[0]

    assert "PREANALISIS TECNICO" in preanalysis_messages[0]["content"]
    assert "REVISION CRITICA" in synthesis_messages[0]["content"]
    assert "BRIEF PREANALISIS E2B" in coder_messages[-1]["content"]
    assert "Brief E2B" in coder_messages[-1]["content"]
    assert "Brief E2B" in synthesis_messages[-1]["content"]

    progress = [
        r for r in store.rows
        if r["event_type"] == "progress.record"
    ]
    assert len(progress) == 1
    assert progress[0]["payload"]["preanalysis"] == "Brief E2B"
    assert progress[0]["payload"]["execution_status"] == "NOT_EXECUTED"


def test_chat_recovers_old_history_after_interleaved_project_activity():
    store = FakeStore()
    runtime = CopilotRuntime(CopilotConfig(), store)
    runtime.conversation_model.chat = Mock(return_value="Respuesta recuperada")

    runtime._record("old-conversation", "user", "Pregunta original", "e2b")
    runtime._record("old-conversation", "assistant", "Respuesta original", "e2b")

    for index in range(25):
        runtime._record(
            "other-conversation", "user", f"Mensaje ajeno {index}", "e2b"
        )
        runtime._record(
            "other-conversation", "assistant", f"Respuesta ajena {index}", "e2b"
        )

    runtime.chat("old-conversation", "Nueva pregunta")

    messages = runtime.conversation_model.chat.call_args.args[0]
    contents = [message["content"] for message in messages]

    assert "Pregunta original" in contents
    assert "Respuesta original" in contents
    assert not any("Mensaje ajeno" in item for item in contents)
    assert not any("Respuesta ajena" in item for item in contents)
