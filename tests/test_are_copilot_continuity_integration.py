import hashlib
import json
import sqlite3
from unittest.mock import Mock

import pytest

from are.continuity import ContinuityError, ContinuityStore
from are.copilot.config import CopilotConfig
from are.copilot.runtime import CopilotError, CopilotRuntime


PROJECT_ID = "are-copilot-integration"
CONVERSATION_ID = "sqlite-real-integration"


def make_evidence():
    evidence = {
        "operation": "repository_status",
        "repository": "/home/arki/ARE-RECOVERY-WORKSPACE/GitHubRestore",
        "observed_at_utc": "2026-12-06T00:00:00+00:00",
        "mode": "READ_ONLY",
        "data": {
            "branch": "bonsai-base",
            "clean": False,
            "untracked": ["are/copilot/", "are/continuity/"],
        },
        "limitations": ["Local state only"],
    }

    canonical = json.dumps(
        evidence,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")

    evidence["evidence_sha256"] = hashlib.sha256(canonical).hexdigest()
    evidence["evidence_status"] = "OBSERVED_LOCAL_STATE"
    return evidence


def make_real_runtime(tmp_path):
    database = tmp_path / "are-continuity-integration.sqlite3"
    store = ContinuityStore(database)

    project_id = store.create_project(
        "ARE Copilot SQLite Integration",
        PROJECT_ID,
    )
    conversation_id = store.start_conversation(
        project_id,
        model="integration-test",
        conversation_id=CONVERSATION_ID,
    )

    runtime = CopilotRuntime(
        CopilotConfig(),
        store,
        project_id=project_id,
        read_only_tools=None,
    )

    runtime.conversation_model.chat = Mock(
        return_value="Respuesta basada en evidencia histórica verificada."
    )

    return runtime, store, project_id, conversation_id


def attach_real_history(store, project_id, conversation_id):
    store.record(
        project_id,
        "note.record",
        {
            "role": "user",
            "content": "Revisa el estado del repositorio.",
        },
        conversation_id=conversation_id,
        subject_id=conversation_id,
        source={"component": "integration-test"},
    )

    evidence = make_evidence()

    store.record(
        project_id,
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


def test_real_sqlite_recovers_verified_history_and_evidence(tmp_path):
    runtime, store, project_id, conversation_id = make_real_runtime(tmp_path)

    evidence = attach_real_history(store, project_id, conversation_id)

    # Verificación independiente del ledger SQLite antes del runtime.
    verification = store.verified_conversation_events(
        project_id,
        conversation_id,
        limit=40,
    )

    assert verification["recovery_status"] == "VERIFIED"
    assert verification["snapshot_consistent"] is True
    assert verification["verification"]["status"] == "VALID"
    assert verification["verification"]["events_checked"] == 2

    result = runtime.chat(
        conversation_id,
        "Recupera el estado anterior del repositorio.",
    )

    assert result["answer"] == (
        "Respuesta basada en evidencia histórica verificada."
    )

    runtime.conversation_model.chat.assert_called_once()

    messages = runtime.conversation_model.chat.call_args.args[0]

    historical_notes = [
        message for message in messages
        if message["role"] == "user"
        and message["content"] == "Revisa el estado del repositorio."
    ]
    assert len(historical_notes) == 1

    evidence_contexts = [
        message for message in messages
        if message["role"] == "system"
        and "REGISTRO HISTORICO DE EVIDENCIA ARE" in message["content"]
    ]

    assert len(evidence_contexts) == 1

    context = evidence_contexts[0]["content"]

    assert "VERIFIED_HISTORICAL_ARE_READ_ONLY_EVIDENCE" in context
    assert evidence["evidence_sha256"] in context
    assert evidence["repository"] in context
    assert "bonsai-base" in context
    assert "Local state only" in context
    assert "historical" in context.lower()

    # La recuperación no debe ejecutar herramientas.
    # El runtime se construyó sin adaptador de herramientas.
    assert result["tool_calls_executed"] == 0
    assert result["tool_calls_attempted"] == 0
    assert result["execution_trace"]["calls_attempted"] == 0

    # El historial nuevo se conserva en la misma base real.
    after = store.verified_conversation_events(
        project_id,
        conversation_id,
        limit=40,
    )
    assert after["verification"]["status"] == "VALID"
    assert len(after["events"]) == 4


def test_real_sqlite_tampering_fails_closed_before_model(tmp_path):
    runtime, store, project_id, conversation_id = make_real_runtime(tmp_path)

    attach_real_history(store, project_id, conversation_id)

    before = store.verified_conversation_events(
        project_id,
        conversation_id,
        limit=40,
    )
    assert before["verification"]["status"] == "VALID"

    # Simular manipulación externa: se elimina el trigger y se altera
    # la procedencia de un evento ya encadenado.
    with sqlite3.connect(store.database) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute(
            """
            UPDATE events
            SET source_json=?
            WHERE project_id=? AND event_type='evidence.attach'
            """,
            (
                '{"component":"tampered","operation":"list_branches"}',
                project_id,
            ),
        )

    with pytest.raises(
        ContinuityError,
        match="CONTINUITY_INTEGRITY_FAILURE",
    ):
        store.verified_conversation_events(
            project_id,
            conversation_id,
            limit=40,
        )

    # El runtime también debe bloquearse antes de llamar al modelo.
    with pytest.raises(
        ContinuityError,
        match="CONTINUITY_INTEGRITY_FAILURE",
    ):
        runtime.chat(
            conversation_id,
            "Continúa usando la evidencia anterior.",
        )

    runtime.conversation_model.chat.assert_not_called()

    # No debe registrar el mensaje nuevo después del fallo de integridad.
    with sqlite3.connect(store.database) as db:
        rows = db.execute(
            """
            SELECT payload_json
            FROM events
            WHERE project_id=? AND event_type='note.record'
            """,
            (project_id,),
        ).fetchall()

    assert not any(
        "Continúa usando la evidencia anterior."
        in payload
        for (payload,) in rows
    )


def test_recovery_reports_when_conversation_history_is_truncated(tmp_path):
    runtime, store, project_id, conversation_id = make_real_runtime(tmp_path)

    # Crear 45 eventos históricos en una conversación real.
    for index in range(45):
        store.record(
            project_id,
            "note.record",
            {
                "role": "user",
                "content": f"Mensaje histórico {index:02d}",
            },
            conversation_id=conversation_id,
            subject_id=conversation_id,
            source={"component": "c2.6-adversarial"},
        )

    recovered = store.verified_conversation_events(
        project_id,
        conversation_id,
        limit=40,
    )

    # La cadena debe seguir íntegra.
    assert recovered["verification"]["status"] == "VALID"

    # No basta con verificar la cadena: hay que informar la cobertura.
    assert recovered.get("events_total") == 45
    assert recovered.get("events_returned") == 40
    assert recovered.get("events_truncated") is True
    assert recovered.get("recovery_status") == "PARTIAL"


def _record_scope_note(store, project_id, conversation_id, content):
    return store.record(
        project_id,
        "note.record",
        {"role": "user", "content": content},
        conversation_id=conversation_id,
        subject_id=conversation_id,
        source={"component": "c2.7-isolation-test"},
    )


def _model_messages_text(runtime):
    messages = runtime.conversation_model.chat.call_args.args[0]
    return "\n".join(message.get("content", "") for message in messages)


def test_c27_a_interleaved_conversations_recover_only_requested_scope(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    conversation_b = store.start_conversation(
        project_id,
        model="integration-test",
        conversation_id="c27-other-conversation",
    )

    _record_scope_note(
        store, project_id, conversation_a, "ONLY_CONVERSATION_A_FIRST"
    )
    _record_scope_note(
        store, project_id, conversation_b, "FOREIGN_CONVERSATION_B_FIRST"
    )
    _record_scope_note(
        store, project_id, conversation_a, "ONLY_CONVERSATION_A_SECOND"
    )
    _record_scope_note(
        store, project_id, conversation_b, "FOREIGN_CONVERSATION_B_SECOND"
    )

    recovered = store.verified_conversation_events(
        project_id, conversation_a, limit=40
    )

    assert recovered["verification"]["status"] == "VALID"
    assert recovered["verification"]["events_checked"] == 4
    assert len(recovered["events"]) == 2
    assert all(
        event["conversation_id"] == conversation_a
        for event in recovered["events"]
    )

    contents = [
        event["payload"]["content"] for event in recovered["events"]
    ]
    assert contents == [
        "ONLY_CONVERSATION_A_FIRST",
        "ONLY_CONVERSATION_A_SECOND",
    ]


def test_c27_b_project_scope_excludes_events_from_other_project(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    other_project_id = store.create_project(
        "ARE C2.7 Isolation Other Project",
        "are-c27-other-project",
    )
    other_conversation = store.start_conversation(
        other_project_id,
        model="integration-test",
        conversation_id="c27-other-project-conversation",
    )

    _record_scope_note(
        store, project_id, conversation_a, "AUTHORIZED_PROJECT_EVENT"
    )
    _record_scope_note(
        store,
        other_project_id,
        other_conversation,
        "FOREIGN_PROJECT_EVENT",
    )

    recovered = store.verified_conversation_events(
        project_id, conversation_a, limit=40
    )

    assert recovered["verification"]["status"] == "VALID"
    assert recovered["verification"]["project_id"] == project_id
    assert recovered["verification"]["events_checked"] == 1
    assert len(recovered["events"]) == 1
    assert recovered["events"][0]["project_id"] == project_id
    assert recovered["events"][0]["conversation_id"] == conversation_a
    assert recovered["events"][0]["payload"]["content"] == (
        "AUTHORIZED_PROJECT_EVENT"
    )


def test_c27_c_evidence_from_other_conversation_never_reaches_model(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    conversation_b = store.start_conversation(
        project_id,
        model="integration-test",
        conversation_id="c27-evidence-other-conversation",
    )

    _record_scope_note(
        store, project_id, conversation_a, "AUTHORIZED_CONVERSATION_CONTEXT"
    )
    foreign_evidence = attach_real_history(
        store, project_id, conversation_b
    )

    runtime.chat(
        conversation_a,
        "Continúa exclusivamente con mi conversación.",
    )

    model_context = _model_messages_text(runtime)

    assert "AUTHORIZED_CONVERSATION_CONTEXT" in model_context
    assert "Revisa el estado del repositorio." not in model_context
    assert foreign_evidence["evidence_sha256"] not in model_context
    assert "VERIFIED_HISTORICAL_ARE_READ_ONLY_EVIDENCE" not in model_context


def test_c27_d_evidence_from_other_project_never_reaches_model(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    other_project_id = store.create_project(
        "ARE C2.7 Evidence Isolation Project",
        "are-c27-evidence-other-project",
    )
    other_conversation = store.start_conversation(
        other_project_id,
        model="integration-test",
        conversation_id="c27-evidence-other-project-conversation",
    )

    _record_scope_note(
        store, project_id, conversation_a, "AUTHORIZED_PROJECT_CONTEXT"
    )
    foreign_evidence = attach_real_history(
        store, other_project_id, other_conversation
    )

    runtime.chat(
        conversation_a,
        "Continúa exclusivamente con mi proyecto.",
    )

    model_context = _model_messages_text(runtime)

    assert "AUTHORIZED_PROJECT_CONTEXT" in model_context
    assert "Revisa el estado del repositorio." not in model_context
    assert foreign_evidence["evidence_sha256"] not in model_context
    assert "VERIFIED_HISTORICAL_ARE_READ_ONLY_EVIDENCE" not in model_context


def _messages_as_text(messages):
    return json.dumps(
        messages,
        ensure_ascii=False,
        sort_keys=True,
    )


def test_c27_e1_code_task_excludes_foreign_conversation_evidence(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    conversation_b = store.start_conversation(
        project_id,
        model="integration-test",
        conversation_id="c27-code-other-conversation",
    )

    _record_scope_note(
        store,
        project_id,
        conversation_a,
        "AUTHORIZED_CODE_TASK_CONTEXT",
    )

    foreign_evidence = attach_real_history(
        store, project_id, conversation_b
    )

    runtime.coder_model.chat = Mock(
        return_value="ANALISIS_TECNICO_NO_EJECUTADO"
    )

    runtime.code_task(
        conversation_a,
        "Analiza exclusivamente el contexto autorizado.",
    )

    runtime.coder_model.chat.assert_called_once()
    assert runtime.conversation_model.chat.call_count == 2

    coder_messages = runtime.coder_model.chat.call_args.args[0]
    preanalysis_messages = runtime.conversation_model.chat.call_args_list[0].args[0]
    synthesis_messages = runtime.conversation_model.chat.call_args_list[1].args[0]

    coder_context = _messages_as_text(coder_messages)
    preanalysis_context = _messages_as_text(preanalysis_messages)
    synthesis_context = _messages_as_text(synthesis_messages)

    assert "AUTHORIZED_CODE_TASK_CONTEXT" in preanalysis_context
    assert "AUTHORIZED_CODE_TASK_CONTEXT" in coder_context
    assert "Revisa el estado del repositorio." not in coder_context
    assert foreign_evidence["evidence_sha256"] not in preanalysis_context
    assert foreign_evidence["evidence_sha256"] not in coder_context

    # La síntesis recibe tarea y resultado técnico, no historial recuperado.
    assert "ANALISIS_TECNICO_NO_EJECUTADO" in synthesis_context
    assert "AUTHORIZED_CODE_TASK_CONTEXT" not in synthesis_context
    assert foreign_evidence["evidence_sha256"] not in synthesis_context


def test_c27_e2_code_task_excludes_foreign_project_evidence(tmp_path):
    runtime, store, project_id, conversation_a = make_real_runtime(tmp_path)

    other_project_id = store.create_project(
        "ARE C2.7 Code Task Other Project",
        "are-c27-code-other-project",
    )
    other_conversation = store.start_conversation(
        other_project_id,
        model="integration-test",
        conversation_id="c27-code-other-project-conversation",
    )

    _record_scope_note(
        store,
        project_id,
        conversation_a,
        "AUTHORIZED_CODE_PROJECT_CONTEXT",
    )

    foreign_evidence = attach_real_history(
        store, other_project_id, other_conversation
    )

    runtime.coder_model.chat = Mock(
        return_value="ANALISIS_TECNICO_PROYECTO_AUTORIZADO"
    )

    runtime.code_task(
        conversation_a,
        "Analiza exclusivamente el proyecto autorizado.",
    )

    runtime.coder_model.chat.assert_called_once()
    assert runtime.conversation_model.chat.call_count == 2

    coder_messages = runtime.coder_model.chat.call_args.args[0]
    preanalysis_messages = runtime.conversation_model.chat.call_args_list[0].args[0]
    synthesis_messages = runtime.conversation_model.chat.call_args_list[1].args[0]

    coder_context = _messages_as_text(coder_messages)
    preanalysis_context = _messages_as_text(preanalysis_messages)
    synthesis_context = _messages_as_text(synthesis_messages)

    assert "AUTHORIZED_CODE_PROJECT_CONTEXT" in preanalysis_context
    assert "AUTHORIZED_CODE_PROJECT_CONTEXT" in coder_context
    assert "Revisa el estado del repositorio." not in coder_context
    assert foreign_evidence["evidence_sha256"] not in preanalysis_context
    assert foreign_evidence["evidence_sha256"] not in coder_context

    assert "ANALISIS_TECNICO_PROYECTO_AUTORIZADO" in synthesis_context
    assert "AUTHORIZED_CODE_PROJECT_CONTEXT" not in synthesis_context
    assert foreign_evidence["evidence_sha256"] not in synthesis_context


def test_c27_e3_code_task_integrity_failure_blocks_both_models(tmp_path):
    runtime, store, project_id, conversation_id = make_real_runtime(tmp_path)

    attach_real_history(store, project_id, conversation_id)

    # Simular manipulación externa de un evento ya encadenado.
    with sqlite3.connect(store.database) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute(
            """
            UPDATE events
            SET source_json=?
            WHERE project_id=? AND event_type='evidence.attach'
            """,
            (
                '{"component":"tampered","operation":"list_branches"}',
                project_id,
            ),
        )

    runtime.coder_model.chat = Mock(
        return_value="ESTO_NO_DEBE_EJECUTARSE"
    )
    runtime.conversation_model.chat = Mock(
        return_value="ESTO_TAMPOCO_DEBE_EJECUTARSE"
    )

    with pytest.raises(
        ContinuityError,
        match="CONTINUITY_INTEGRITY_FAILURE",
    ):
        runtime.code_task(
            conversation_id,
            "TAREA_QUE_NO_DEBE_LLEGAR_A_NINGUN_MODELO",
        )

    runtime.coder_model.chat.assert_not_called()
    runtime.conversation_model.chat.assert_not_called()

    with sqlite3.connect(store.database) as db:
        rows = db.execute(
            """
            SELECT payload_json
            FROM events
            WHERE project_id=?
            """,
            (project_id,),
        ).fetchall()

    assert not any(
        "TAREA_QUE_NO_DEBE_LLEGAR_A_NINGUN_MODELO" in payload
        for (payload,) in rows
    )
