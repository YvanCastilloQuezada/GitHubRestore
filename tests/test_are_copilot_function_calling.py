import json
import hashlib
from unittest.mock import Mock

import pytest

from are.copilot.config import CopilotConfig
from are.copilot.runtime import CopilotRuntime, CopilotError


class FakeStore:
    def __init__(self):
        self.rows = []

    def events(self, project_id, limit=100):
        return list(self.rows)[-limit:]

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
        self.rows.append({
            "project_id": project_id,
            "event_type": event_type,
            "payload": payload,
            **kwargs,
            "sequence": len(self.rows) + 1,
        })


class FakeTools:
    TOOL_NAMES = {
        "list_repositories",
        "repository_status",
        "list_branches",
        "recent_commits",
        "list_worktrees",
    }

    def __init__(self):
        self.calls = []

    def invoke(self, name, arguments):
        self.calls.append((name, arguments))
        evidence = {
            "operation": name,
            "repository": arguments.get("repository"),
            "observed_at_utc": "2026-12-06T00:00:00+00:00",
            "mode": "READ_ONLY",
            "data": {"branch": "bonsai-base", "clean": False},
            "limitations": ["Local state only"],
        }

        canonical = json.dumps(
            evidence,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")

        evidence["evidence_sha256"] = hashlib.sha256(canonical).hexdigest()
        evidence["evidence_status"] = "OBSERVED_LOCAL_STATE"
        return evidence


def make_runtime():
    store = FakeStore()
    tools = FakeTools()
    runtime = CopilotRuntime(
        CopilotConfig(),
        store,
        read_only_tools=tools,
    )
    return runtime, store, tools


def tool_response(name="repository_status", arguments=None, call_id="call-1"):
    if arguments is None:
        arguments = {"repository": "/home/arki/ARE-RECOVERY-WORKSPACE/GitHubRestore"}

    return {
        "content": "",
        "tool_calls": [{
            "id": call_id,
            "type": "function",
            "function": {
                "name": name,
                "arguments": json.dumps(arguments),
            },
        }],
        "finish_reason": "tool_calls",
    }


def final_response(content="Estado consultado: bonsai-base."):
    return {
        "content": content,
        "tool_calls": [],
        "finish_reason": "stop",
    }


def test_tool_call_cycle_executes_and_returns_final_answer():
    runtime, store, tools = make_runtime()

    runtime.conversation_model.chat_completion = Mock(side_effect=[
        tool_response(),
        final_response(),
    ])

    result = runtime.chat("conv-1", "Consulta el estado del repositorio")

    assert result["answer"] == "Estado consultado: bonsai-base."
    assert result["tool_calls_executed"] == 1
    assert tools.calls[0][0] == "repository_status"

    evidence_events = [
        row for row in store.rows
        if row["event_type"] == "evidence.attach"
    ]
    assert len(evidence_events) == 1
    evidence = evidence_events[0]["payload"]["evidence"]
    material = {
        key: value
        for key, value in evidence.items()
        if key not in {"evidence_sha256", "evidence_status"}
    }
    canonical = json.dumps(
        material,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    assert evidence["evidence_sha256"] == hashlib.sha256(canonical).hexdigest()


def test_tool_result_is_returned_with_matching_tool_call_id():
    runtime, _, _ = make_runtime()

    runtime.conversation_model.chat_completion = Mock(side_effect=[
        tool_response(call_id="call-xyz"),
        final_response(),
    ])

    runtime.chat("conv-2", "Consulta el estado")

    second_request = runtime.conversation_model.chat_completion.call_args_list[1]
    messages = second_request.args[0]

    tool_messages = [message for message in messages if message["role"] == "tool"]
    assert len(tool_messages) == 1
    assert tool_messages[0]["tool_call_id"] == "call-xyz"


def test_unknown_tool_is_rejected_before_execution():
    runtime, _, tools = make_runtime()

    runtime.conversation_model.chat_completion = Mock(
        return_value=tool_response(name="execute_shell")
    )

    with pytest.raises(CopilotError, match="TOOL_NAME_NOT_AUTHORIZED"):
        runtime.chat("conv-3", "Ejecuta algo")

    assert tools.calls == []


def test_invalid_json_arguments_are_rejected():
    runtime, _, tools = make_runtime()
    response = tool_response()
    response["tool_calls"][0]["function"]["arguments"] = '{"repository":'

    runtime.conversation_model.chat_completion = Mock(return_value=response)

    with pytest.raises(CopilotError, match="TOOL_ARGUMENTS_INVALID_JSON"):
        runtime.chat("conv-4", "Consulta")

    assert tools.calls == []


def test_duplicate_json_keys_are_rejected():
    runtime, _, tools = make_runtime()
    response = tool_response()
    response["tool_calls"][0]["function"]["arguments"] = (
        '{"repository":"/tmp/a","repository":"/tmp/b"}'
    )

    runtime.conversation_model.chat_completion = Mock(return_value=response)

    with pytest.raises(CopilotError, match="TOOL_ARGUMENTS_INVALID_JSON"):
        runtime.chat("conv-5", "Consulta")

    assert tools.calls == []


def test_multiple_parallel_calls_are_rejected():
    runtime, _, tools = make_runtime()
    response = tool_response()
    second = tool_response(call_id="call-2")["tool_calls"][0]
    response["tool_calls"].append(second)

    runtime.conversation_model.chat_completion = Mock(return_value=response)

    with pytest.raises(CopilotError, match="PARALLEL_TOOL_CALLS_NOT_ALLOWED"):
        runtime.chat("conv-6", "Consulta")

    assert tools.calls == []


def test_invalid_evidence_is_not_attached():
    runtime, store, tools = make_runtime()

    tools.invoke = Mock(return_value={
        "operation": "repository_status",
        "repository": "/tmp/repo",
        "observed_at_utc": "2026-12-06T00:00:00+00:00",
        "mode": "READ_ONLY",
        "data": {"branch": "main"},
        "limitations": [],
        "evidence_sha256": "a" * 64,
        "evidence_status": "OBSERVED_LOCAL_STATE",
    })

    runtime.conversation_model.chat_completion = Mock(side_effect=[
        tool_response(),
        final_response("No hay evidencia válida."),
    ])

    runtime.chat("conv-7", "Consulta")

    assert not [
        row for row in store.rows
        if row["event_type"] == "evidence.attach"
    ]


def test_tool_call_limit_is_enforced():
    runtime, _, tools = make_runtime()

    responses = [
        tool_response(call_id=f"call-{i}")
        for i in range(1, 7)
    ]
    runtime.conversation_model.chat_completion = Mock(side_effect=responses)

    with pytest.raises(CopilotError, match="MAX_TOOL_CALLS_EXCEEDED"):
        runtime.chat("conv-8", "Consulta repetitiva")

    assert len(tools.calls) == 5


def test_tool_errors_are_returned_as_failed_results():
    runtime, store, tools = make_runtime()
    tools.invoke = Mock(side_effect=RuntimeError("Repository not found"))

    runtime.conversation_model.chat_completion = Mock(side_effect=[
        tool_response(),
        final_response("La consulta falló."),
    ])

    result = runtime.chat("conv-9", "Consulta un repositorio")

    assert result["tool_calls_executed"] == 1
    assert any(
        row["payload"].get("kind") == "tool_error"
        for row in store.rows
    )

    second_request = runtime.conversation_model.chat_completion.call_args_list[1]
    messages = second_request.args[0]
    tool_message = [m for m in messages if m["role"] == "tool"][0]
    assert '"ok":false' in tool_message["content"]


def _attach_historical_evidence(runtime, store, conversation_id):
    evidence = runtime.read_only_tools.invoke(
        "repository_status",
        {"repository": "/home/arki/ARE-RECOVERY-WORKSPACE/GitHubRestore"},
    )
    store.record(
        "are-copilot",
        "evidence.attach",
        {
            "kind": "are_read_only_tool_result",
            "operation": "repository_status",
            "evidence": evidence,
        },
        conversation_id=conversation_id,
        subject_id=conversation_id,
        source={
            "component": "are.copilot",
            "operation": "repository_status",
            "evidence_sha256": evidence["evidence_sha256"],
        },
    )
    return evidence


def test_historical_evidence_is_recovered_as_verified_system_context():
    runtime, store, tools = make_runtime()
    conversation_id = "historical-evidence-valid"
    evidence = _attach_historical_evidence(runtime, store, conversation_id)
    tools.calls.clear()

    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response("Evidencia histórica recuperada.")
    )

    result = runtime.chat(conversation_id, "Recupera la consulta anterior.")

    assert result["tool_calls_executed"] == 0
    assert tools.calls == []

    messages = runtime.conversation_model.chat_completion.call_args.args[0]
    contexts = [
        message for message in messages
        if message["role"] == "system"
        and "REGISTRO HISTORICO DE EVIDENCIA ARE" in message["content"]
    ]

    assert len(contexts) == 1
    assert "VERIFIED_HISTORICAL_ARE_READ_ONLY_EVIDENCE" in contexts[0]["content"]
    assert evidence["evidence_sha256"] in contexts[0]["content"]
    assert evidence["repository"] in contexts[0]["content"]
    assert "bonsai-base" in contexts[0]["content"]


def test_tampered_historical_evidence_hash_fails_before_model_or_user_record():
    runtime, store, tools = make_runtime()
    conversation_id = "historical-evidence-tampered"
    evidence = _attach_historical_evidence(runtime, store, conversation_id)
    tools.calls.clear()

    evidence["data"]["branch"] = "branch-manipulada"

    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response()
    )

    with pytest.raises(CopilotError, match="HISTORICAL_EVIDENCE_HASH_INVALID"):
        runtime.chat(conversation_id, "Recupera la evidencia.")

    runtime.conversation_model.chat_completion.assert_not_called()
    assert tools.calls == []
    assert not any(
        row["event_type"] == "note.record"
        and row["payload"].get("content") == "Recupera la evidencia."
        for row in store.rows
    )


def test_historical_evidence_source_hash_mismatch_fails_closed():
    runtime, store, tools = make_runtime()
    conversation_id = "historical-evidence-source-mismatch"
    _attach_historical_evidence(runtime, store, conversation_id)
    tools.calls.clear()

    evidence_event = next(
        row for row in store.rows if row["event_type"] == "evidence.attach"
    )
    evidence_event["source"]["evidence_sha256"] = "0" * 64

    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response()
    )

    with pytest.raises(
        CopilotError,
        match="HISTORICAL_EVIDENCE_SOURCE_HASH_MISMATCH",
    ):
        runtime.chat(conversation_id, "Recupera la evidencia.")

    runtime.conversation_model.chat_completion.assert_not_called()
    assert tools.calls == []


def test_invalid_continuity_verification_fails_before_model():
    runtime, store, tools = make_runtime()
    conversation_id = "historical-invalid-chain"

    store.verified_conversation_events = Mock(return_value={
        "verification": {"status": "INVALID"},
        "events": [],
        "events_total": 0,
        "events_returned": 0,
        "events_truncated": False,
        "recovery_status": "VERIFIED",
        "snapshot_consistent": True,
    })

    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response()
    )

    with pytest.raises(CopilotError, match="CONTINUITY_RECOVERY_NOT_VERIFIED"):
        runtime.chat(conversation_id, "Continúa.")

    runtime.conversation_model.chat_completion.assert_not_called()
    assert tools.calls == []


def test_historical_evidence_source_operation_mismatch_fails_closed():
    runtime, store, tools = make_runtime()
    conversation_id = "historical-operation-mismatch"
    _attach_historical_evidence(runtime, store, conversation_id)
    tools.calls.clear()

    evidence_event = next(
        row for row in store.rows if row["event_type"] == "evidence.attach"
    )
    evidence_event["source"]["operation"] = "list_branches"

    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response()
    )

    with pytest.raises(
        CopilotError,
        match="HISTORICAL_EVIDENCE_SOURCE_OPERATION_MISMATCH",
    ):
        runtime.chat(conversation_id, "Recupera.")

    runtime.conversation_model.chat_completion.assert_not_called()
    assert tools.calls == []


def _assert_c26_recovery_rejected(runtime, store, conversation_id, error):
    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response()
    )
    request = "Solicitud que no debe persistirse."

    with pytest.raises(CopilotError, match=error):
        runtime.chat(conversation_id, request)

    runtime.conversation_model.chat_completion.assert_not_called()
    assert not any(
        row["event_type"] == "note.record"
        and isinstance(row.get("payload"), dict)
        and row["payload"].get("content") == request
        for row in store.rows
    )


def test_c26_rejects_event_from_another_project():
    runtime, store, _ = make_runtime()
    conversation_id = "c26-wrong-project"
    runtime._record(conversation_id, "user", "Historial previo", "e2b")

    original_verifier = store.verified_conversation_events

    def adulterated_verifier(project_id, requested_conversation, *, limit=40):
        recovered = original_verifier(
            project_id, requested_conversation, limit=limit
        )
        recovered["events"][0]["project_id"] = "otro-proyecto"
        return recovered

    store.verified_conversation_events = adulterated_verifier

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_EVENT_SCOPE_MISMATCH",
    )


def test_c26_rejects_event_from_another_conversation():
    runtime, store, _ = make_runtime()
    conversation_id = "c26-wrong-conversation"
    runtime._record(conversation_id, "user", "Historial previo", "e2b")

    original_verifier = store.verified_conversation_events

    def adulterated_verifier(project_id, requested_conversation, *, limit=40):
        recovered = original_verifier(
            project_id, requested_conversation, limit=limit
        )
        recovered["events"][0]["conversation_id"] = "otra-conversacion"
        return recovered

    store.verified_conversation_events = adulterated_verifier

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_EVENT_SCOPE_MISMATCH",
    )


def test_c26_rejects_duplicate_event_sequence():
    runtime, store, _ = make_runtime()
    conversation_id = "c26-duplicate-sequence"
    runtime._record(conversation_id, "user", "Primero", "e2b")
    runtime._record(conversation_id, "assistant", "Segundo", "e2b")

    store.rows[-1]["sequence"] = store.rows[-2]["sequence"]

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_EVENT_SEQUENCE_INVALID",
    )


def test_c26_rejects_malformed_note_payload():
    runtime, store, _ = make_runtime()
    conversation_id = "c26-malformed-note"

    store.record(
        "are-copilot",
        "note.record",
        None,
        conversation_id=conversation_id,
        subject_id=conversation_id,
        source={},
    )

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_NOTE_PAYLOAD_INVALID",
    )


def test_c26_partial_recovery_is_preserved_in_evidence_context():
    runtime, store, _ = make_runtime()
    conversation_id = "c26-partial-evidence"

    runtime._record(
        conversation_id, "user", "Observación anterior", "e2b"
    )
    evidence = _attach_historical_evidence(
        runtime, store, conversation_id
    )

    original_verifier = store.verified_conversation_events

    def partial_verifier(project_id, requested_conversation, *, limit=40):
        return original_verifier(
            project_id, requested_conversation, limit=1
        )

    store.verified_conversation_events = partial_verifier
    runtime.conversation_model.chat_completion = Mock(
        return_value=final_response("Evidencia parcial recibida.")
    )

    runtime.chat(conversation_id, "Continúa con la evidencia disponible.")

    messages = runtime.conversation_model.chat_completion.call_args.args[0]
    contexts = [
        message["content"]
        for message in messages
        if message["role"] == "system"
        and "REGISTRO HISTORICO DE EVIDENCIA ARE" in message["content"]
    ]

    assert len(contexts) == 1
    assert '"recovery_status":"PARTIAL"' in contexts[0]
    assert '"events_total":2' in contexts[0]
    assert '"events_returned":1' in contexts[0]
    assert '"events_truncated":true' in contexts[0]
    assert evidence["evidence_sha256"] in contexts[0]



def test_c27_rejects_verification_from_another_project():
    runtime, store, _ = make_runtime()
    conversation_id = "c27-wrong-verification-project"
    runtime._record(conversation_id, "user", "Historial previo", "e2b")

    original_verifier = store.verified_conversation_events

    def adulterated_verifier(project_id, requested_conversation, *, limit=40):
        recovered = original_verifier(
            project_id, requested_conversation, limit=limit
        )
        recovered["verification"]["project_id"] = "otro-proyecto"
        return recovered

    store.verified_conversation_events = adulterated_verifier

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_RECOVERY_NOT_VERIFIED",
    )


def test_c27_rejects_invalid_events_checked_metadata():
    runtime, store, _ = make_runtime()
    conversation_id = "c27-invalid-events-checked"
    runtime._record(conversation_id, "user", "Historial previo", "e2b")

    original_verifier = store.verified_conversation_events

    def adulterated_verifier(project_id, requested_conversation, *, limit=40):
        recovered = original_verifier(
            project_id, requested_conversation, limit=limit
        )
        recovered["verification"]["events_checked"] = True
        return recovered

    store.verified_conversation_events = adulterated_verifier

    _assert_c26_recovery_rejected(
        runtime, store, conversation_id,
        "CONTINUITY_RECOVERY_NOT_VERIFIED",
    )


def test_c27_partial_recovery_warns_without_historical_evidence():
    runtime, store, _ = make_runtime()
    conversation_id = "c27-partial-without-evidence"

    runtime._record(
        conversation_id, "user", "Primer mensaje histórico", "e2b"
    )
    runtime._record(
        conversation_id, "assistant", "Respuesta histórica", "e2b"
    )

    original_verifier = store.verified_conversation_events

    def partial_verifier(project_id, requested_conversation, *, limit=40):
        return original_verifier(
            project_id, requested_conversation, limit=1
        )

    store.verified_conversation_events = partial_verifier

    messages = runtime._history(conversation_id)

    warnings = [
        message["content"]
        for message in messages
        if message["role"] == "system"
        and "ADVERTENCIA DE RECUPERACION PARCIAL" in message["content"]
    ]

    assert len(warnings) == 1
    assert "no contiene todos los eventos" in warnings[0]
    assert not any(
        "REGISTRO HISTORICO DE EVIDENCIA ARE" in message["content"]
        for message in messages
    )
