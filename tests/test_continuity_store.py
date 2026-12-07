import sqlite3
import pytest
from are.continuity import ContinuityError, ContinuityStore


def make_store(tmp_path):
    s = ContinuityStore(tmp_path / "memory.sqlite3")
    p = s.create_project("ARE")
    return s, p


def test_append_only_triggers_reject_update_and_delete(tmp_path):
    s, p = make_store(tmp_path)
    ev = s.record(p, "note.record", {"note": "preserve"})
    with sqlite3.connect(s.database) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE events SET status='deleted' WHERE event_id=?", (ev["event_id"],))
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM events WHERE event_id=?", (ev["event_id"],))


def test_hash_chain_and_restart(tmp_path):
    db = tmp_path / "memory.sqlite3"
    s = ContinuityStore(db)
    p = s.create_project("ARE")
    s.record(p, "objective.set", {"objective": "Keep context"}, status="active")
    s.record(p, "progress.record", {"result": "P0.2 test"}, status="verified")
    assert s.verify(p)["status"] == "VALID"
    reopened = ContinuityStore(db)
    assert reopened.verify(p)["status"] == "VALID"
    assert reopened.resume_packet(p)["event_count"] == 2


def test_idempotency_compares_full_event(tmp_path):
    s, p = make_store(tmp_path)
    s.record(p, "note.record", {"note": "A"}, status="recorded",
             source={"kind": "user"}, idempotency_key="k1")
    again = s.record(p, "note.record", {"note": "A"}, status="recorded",
                     source={"kind": "user"}, idempotency_key="k1")
    assert again["sequence"] == 1
    with pytest.raises(ContinuityError):
        s.record(p, "progress.record", {"note": "A"}, status="recorded",
                 source={"kind": "user"}, idempotency_key="k1")


def test_project_isolation_and_conversation_binding(tmp_path):
    s, p1 = make_store(tmp_path)
    p2 = s.create_project("Other")
    c = s.start_conversation(p1, model="Gemma 4")
    with pytest.raises(ContinuityError):
        s.record(p2, "note.record", {"x": 1}, conversation_id=c)
    assert s.resume_packet(p2)["event_count"] == 0


def test_objective_and_decision_supersession(tmp_path):
    s, p = make_store(tmp_path)
    s.record(p, "objective.set", {"objective": "Old"}, subject_id="obj-old", status="active")
    s.record(p, "objective.supersede",
             {"supersedes_subject_id": "obj-old",
              "new_subject_id": "obj-new",
              "replacement": {"objective": "New"}},
             status="accepted")
    s.record(p, "decision.record", {"decision": "Use SQLite"}, subject_id="d1", status="accepted")
    s.record(p, "decision.supersede",
             {"supersedes_subject_id": "d1",
              "new_subject_id": "d2",
              "replacement": {"decision": "Use SQLite plus hash chain"}},
             status="accepted")
    packet = s.resume_packet(p)
    assert [x["subject_id"] for x in packet["current_objectives"]] == ["obj-new"]
    assert [x["subject_id"] for x in packet["active_decisions"]] == ["d2"]


def test_invalid_nonfinite_json_rejected(tmp_path):
    s, p = make_store(tmp_path)
    with pytest.raises(ContinuityError):
        s.record(p, "note.record", {"bad": float("nan")})


def test_unknown_project_and_event_type_rejected(tmp_path):
    s = ContinuityStore(tmp_path / "memory.sqlite3")
    with pytest.raises(ContinuityError):
        s.record("missing", "note.record", {"x": 1})
    p = s.create_project("ARE")
    with pytest.raises(ContinuityError):
        s.record(p, "made.up", {"x": 1})


def test_v1_migration(tmp_path):
    db = tmp_path / "legacy.sqlite3"
    conn = sqlite3.connect(db)
    conn.executescript("""
        CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO schema_meta VALUES('schema_version','1');
        CREATE TABLE projects (project_id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE TABLE conversations (conversation_id TEXT PRIMARY KEY, project_id TEXT NOT NULL, model TEXT, started_at TEXT NOT NULL, metadata_json TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT NOT NULL UNIQUE,
            idempotency_key TEXT UNIQUE, project_id TEXT NOT NULL, conversation_id TEXT,
            event_type TEXT NOT NULL, subject_id TEXT, status TEXT NOT NULL,
            payload_json TEXT NOT NULL, source_json TEXT NOT NULL,
            content_sha256 TEXT NOT NULL, created_at TEXT NOT NULL
        );
    """)
    import hashlib, json
    payload = json.dumps({"objective":"legacy"}, sort_keys=True, separators=(",",":"), ensure_ascii=False)
    conn.execute("INSERT INTO projects VALUES('p','Legacy','2026-01-01T00:00:00+00:00')")
    conn.execute(
        "INSERT INTO events(event_id,project_id,event_type,status,payload_json,source_json,content_sha256,created_at) VALUES(?,?,?,?,?,?,?,?)",
        ("e1","p","objective.set","active",payload,"{}",hashlib.sha256(payload.encode()).hexdigest(),"2026-01-01T00:00:01+00:00")
    )
    conn.commit()
    conn.close()
    migrated = ContinuityStore(db)
    assert migrated.verify("p")["status"] == "VALID"
    assert migrated.resume_packet("p")["event_count"] == 1


def test_integrity_detects_tampering_after_trigger_bypass(tmp_path):
    s, p = make_store(tmp_path)
    s.record(p, "note.record", {"note": "original"})
    # Simulate out-of-band tampering by dropping the guard: verification must detect it.
    with sqlite3.connect(s.database) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute("UPDATE events SET payload_json='{\"note\":\"tampered\"}' WHERE project_id=?", (p,))
    assert s.verify(p)["status"] == "INVALID"


def test_conversation_events_are_scoped_and_survive_interleaved_activity(tmp_path):
    from are.continuity import ContinuityStore

    db = tmp_path / "conversation-history.sqlite3"
    store = ContinuityStore(db)

    project = store.create_project("History isolation", "history-isolation")
    target = store.start_conversation(
        project, conversation_id="history-target"
    )
    other = store.start_conversation(
        project, conversation_id="history-other"
    )

    store.record(
        project, "note.record",
        {"role": "user", "content": "pregunta antigua"},
        conversation_id=target,
    )
    store.record(
        project, "note.record",
        {"role": "assistant", "content": "respuesta antigua"},
        conversation_id=target,
    )

    for index in range(50):
        store.record(
            project, "note.record",
            {"role": "user", "content": f"otra conversación {index}"},
            conversation_id=other,
        )

    reopened = ContinuityStore(db)
    events = reopened.conversation_events(
        project, target, limit=40
    )

    assert len(events) == 2
    assert all(e["conversation_id"] == target for e in events)
    assert events[0]["payload"]["content"] == "pregunta antigua"
    assert events[1]["payload"]["content"] == "respuesta antigua"
    assert reopened.conversation_exists(project, target)
    assert reopened.conversation_exists(project, other)
    assert not reopened.conversation_exists(project, "unknown-conversation")


def test_conversation_events_reject_foreign_project(tmp_path):
    from are.continuity import ContinuityStore, ContinuityError

    store = ContinuityStore(tmp_path / "foreign-history.sqlite3")
    p1 = store.create_project("Project one", "history-p1")
    p2 = store.create_project("Project two", "history-p2")
    conversation = store.start_conversation(
        p1, conversation_id="history-private"
    )

    with pytest.raises(ContinuityError):
        store.conversation_events(p2, conversation, limit=40)


def test_verified_conversation_events_uses_one_valid_project_snapshot(tmp_path):
    store, project = make_store(tmp_path)
    target = store.start_conversation(project, conversation_id="verified-target")
    other = store.start_conversation(project, conversation_id="verified-other")

    store.record(
        project, "note.record",
        {"role": "user", "content": "Pregunta original"},
        conversation_id=target,
    )
    store.record(
        project, "evidence.attach",
        {"kind": "are_read_only_tool_result", "operation": "repository_status"},
        conversation_id=target,
    )
    store.record(
        project, "note.record",
        {"role": "user", "content": "Mensaje ajeno"},
        conversation_id=other,
    )

    result = store.verified_conversation_events(
        project, target, limit=40
    )

    assert result["recovery_status"] == "VERIFIED"
    assert result["snapshot_consistent"] is True
    assert result["verification"]["status"] == "VALID"
    assert result["verification"]["events_checked"] == 3
    assert [event["event_type"] for event in result["events"]] == [
        "note.record",
        "evidence.attach",
    ]
    assert all(event["conversation_id"] == target for event in result["events"])


def test_verified_conversation_events_rejects_tampered_project_chain(tmp_path):
    store, project = make_store(tmp_path)
    conversation = store.start_conversation(
        project, conversation_id="verified-tampered"
    )

    event = store.record(
        project, "note.record",
        {"role": "user", "content": "Original"},
        conversation_id=conversation,
    )

    with sqlite3.connect(store.database) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute(
            "UPDATE events SET payload_json=? WHERE event_id=?",
            ('{"role":"user","content":"ALTERADO"}', event["event_id"]),
        )

    with pytest.raises(
        ContinuityError,
        match="CONTINUITY_INTEGRITY_FAILURE",
    ):
        store.verified_conversation_events(project, conversation)


def test_verified_conversation_events_rejects_invalid_limits(tmp_path):
    store, project = make_store(tmp_path)
    conversation = store.start_conversation(
        project, conversation_id="verified-limits"
    )

    for invalid in (0, -1, 10001, True, False, 1.5):
        with pytest.raises(ContinuityError):
            store.verified_conversation_events(
                project, conversation, limit=invalid
            )


def test_verified_conversation_events_rejects_foreign_conversation(tmp_path):
    store, project_one = make_store(tmp_path)
    project_two = store.create_project("Other", "verified-other-project")
    conversation = store.start_conversation(
        project_one, conversation_id="verified-private"
    )

    with pytest.raises(ContinuityError):
        store.verified_conversation_events(project_two, conversation)

