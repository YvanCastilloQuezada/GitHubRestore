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



def test_reopen_rejects_nonfunctional_append_only_triggers(tmp_path):
    db_path = tmp_path / "weak-triggers.sqlite3"
    store = ContinuityStore(db_path)
    project = store.create_project("Trigger validation")
    store.record(project, "note.record", {"note": "original"})

    with sqlite3.connect(db_path) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute("DROP TRIGGER events_no_delete")

        db.execute("""
            CREATE TRIGGER events_no_update
            BEFORE UPDATE ON events
            WHEN 0
            BEGIN
                SELECT RAISE(ABORT, 'blocked');
            END
        """)

        db.execute("""
            CREATE TRIGGER events_no_delete
            BEFORE DELETE ON events
            WHEN 0
            BEGIN
                SELECT RAISE(ABORT, 'blocked');
            END
        """)

    with pytest.raises(
        ContinuityError,
        match="trigger set differs from canonical definitions|differs from canonical definition",
    ):
        ContinuityStore(db_path)

    # Validation must not silently repair or rewrite the altered database.
    with sqlite3.connect(db_path) as db:
        status = db.execute(
            "SELECT status FROM events WHERE project_id=?",
            (project,),
        ).fetchone()[0]

    assert status == "recorded"


def test_concurrent_initializers_serialize_schema_creation(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    db_path = tmp_path / "concurrent-init.sqlite3"
    workers = 4
    barrier = Barrier(workers)

    def initialize_worker(number):
        barrier.wait(timeout=15)
        store = ContinuityStore(db_path)
        return store.create_project(
            f"Concurrent worker {number}",
            project_id=f"concurrent-{number}",
        )

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [
            executor.submit(initialize_worker, number)
            for number in range(workers)
        ]
        project_ids = [future.result(timeout=45) for future in futures]

    assert len(set(project_ids)) == workers

    final_store = ContinuityStore(db_path)
    projects = final_store.list_projects()

    assert len(projects) == workers
    assert {item["project_id"] for item in projects} == {
        f"concurrent-{number}" for number in range(workers)
    }

    assert final_store.verify("concurrent-0")["status"] == "VALID"


def test_multiprocess_initializers_serialize_schema_creation(tmp_path):
    import multiprocessing

    db_path = str(tmp_path / "multiprocess-init.sqlite3")
    workers = 4
    context = multiprocessing.get_context("fork")
    barrier = context.Barrier(workers)
    queue = context.Queue()

    def initialize_worker(number, database, worker_barrier, result_queue):
        try:
            worker_barrier.wait(timeout=20)
            store = ContinuityStore(database)
            project = store.create_project(
                f"Process worker {number}",
                project_id=f"process-{number}",
            )
            result_queue.put(("OK", project))
        except Exception as exc:
            result_queue.put(("ERROR", repr(exc)))

    processes = [
        context.Process(
            target=initialize_worker,
            args=(number, db_path, barrier, queue),
        )
        for number in range(workers)
    ]

    for process in processes:
        process.start()

    for process in processes:
        process.join(timeout=45)

    for process in processes:
        if process.is_alive():
            process.terminate()
            process.join()
            raise AssertionError("Initializer process timed out")

    results = [queue.get(timeout=10) for _ in range(workers)]

    assert all(process.exitcode == 0 for process in processes)
    assert all(result[0] == "OK" for result in results), results
    assert len({result[1] for result in results}) == workers

    final_store = ContinuityStore(db_path)
    projects = final_store.list_projects()

    assert len(projects) == workers
    assert {item["project_id"] for item in projects} == {
        f"process-{number}" for number in range(workers)
    }


def _create_v1_database(db_path):
    import hashlib
    import json

    conn = sqlite3.connect(db_path)
    conn.executescript("""
        CREATE TABLE schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        INSERT INTO schema_meta VALUES('schema_version','1');

        CREATE TABLE projects (
            project_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE conversations (
            conversation_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            model TEXT,
            started_at TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            idempotency_key TEXT UNIQUE,
            project_id TEXT NOT NULL,
            conversation_id TEXT,
            event_type TEXT NOT NULL,
            subject_id TEXT,
            status TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            source_json TEXT NOT NULL,
            content_sha256 TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)

    payload = json.dumps(
        {"objective": "rollback-test"},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    conn.execute(
        "INSERT INTO projects VALUES(?,?,?)",
        ("rollback-project", "Rollback", "2026-01-01T00:00:00+00:00"),
    )
    conn.execute(
        """INSERT INTO events
        (event_id,project_id,event_type,status,payload_json,
         source_json,content_sha256,created_at)
        VALUES(?,?,?,?,?,?,?,?)""",
        (
            "rollback-event",
            "rollback-project",
            "objective.set",
            "active",
            payload,
            "{}",
            hashlib.sha256(payload.encode()).hexdigest(),
            "2026-01-01T00:00:01+00:00",
        ),
    )
    conn.commit()
    conn.close()


def _database_snapshot(db_path):
    conn = sqlite3.connect(db_path)
    try:
        schema = conn.execute("""
            SELECT type,name,tbl_name,sql
            FROM sqlite_master
            WHERE name NOT LIKE 'sqlite_%'
            ORDER BY type,name
        """).fetchall()

        tables = {}
        for table in ("schema_meta", "projects", "conversations", "events"):
            exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()

            if exists:
                tables[table] = conn.execute(
                    f'SELECT * FROM "{table}" ORDER BY rowid'
                ).fetchall()

        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

        # Capture AUTOINCREMENT state, which sqlite_master filtering excludes.
        sequence_state = []
        sequence_table = conn.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if sequence_table:
            sequence_state = conn.execute(
                "SELECT name,seq FROM sqlite_sequence ORDER BY name"
            ).fetchall()

        return schema, tables, journal_mode, sequence_state
    finally:
        conn.close()


def test_v1_migration_rolls_back_completely_on_failure(tmp_path, monkeypatch):
    db_path = tmp_path / "v1-rollback.sqlite3"
    _create_v1_database(db_path)

    # Preserve a historical AUTOINCREMENT high-water mark above MAX(sequence).
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE sqlite_sequence SET seq=900 WHERE name='events'"
    )
    conn.commit()
    conn.close()

    before = _database_snapshot(db_path)

    def fail_trigger_creation(conn):
        raise RuntimeError("INJECTED_MIGRATION_FAILURE")

    monkeypatch.setattr(
        ContinuityStore,
        "_create_event_triggers",
        staticmethod(fail_trigger_creation),
    )

    with pytest.raises(RuntimeError, match="INJECTED_MIGRATION_FAILURE"):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after[0] == before[0]
    assert after[1] == before[1]
    assert after[3] == before[3]
    assert after[2].lower() == 'wal'


def test_future_schema_version_rejected_without_mutation(tmp_path):
    db_path = tmp_path / "future-version.sqlite3"

    store = ContinuityStore(db_path)
    project = store.create_project("Future version")
    store.record(project, "note.record", {"note": "preserve"})

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE schema_meta SET value='999' WHERE key='schema_version'"
        )

    before = _database_snapshot(db_path)

    with pytest.raises(
        ContinuityError,
        match="unsupported schema version",
    ):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)
    assert after == before


def test_valid_v2_reopen_preserves_historical_rows(tmp_path):
    db_path = tmp_path / "v2-preservation.sqlite3"

    store = ContinuityStore(db_path)
    project = store.create_project("V2 preservation")
    store.record(
        project,
        "objective.set",
        {"objective": "Preserve historical data"},
        status="active",
    )
    store.record(
        project,
        "note.record",
        {"note": "Second historical event"},
    )

    before = _database_snapshot(db_path)

    reopened = ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after == before
    assert reopened.verify(project)["status"] == "VALID"
    assert reopened.resume_packet(project)["event_count"] == 2


def test_reopen_rejects_selective_trigger_bypass(tmp_path):
    db_path = tmp_path / "selective-trigger-bypass.sqlite3"
    store = ContinuityStore(db_path)
    project = store.create_project("Selective trigger validation")
    event = store.record(
        project,
        "objective.set",
        {"objective": "Protect objective history"},
        status="active",
    )

    with sqlite3.connect(db_path) as db:
        db.execute("DROP TRIGGER events_no_update")
        db.execute("""
            CREATE TRIGGER events_no_update
            BEFORE UPDATE ON events
            WHEN NOT (
                (
                    OLD.event_hash = 'PENDING'
                    AND NEW.event_hash <> 'PENDING'
                    AND OLD.sequence IS NEW.sequence
                    AND OLD.event_id IS NEW.event_id
                    AND OLD.idempotency_key IS NEW.idempotency_key
                    AND OLD.project_id IS NEW.project_id
                    AND OLD.conversation_id IS NEW.conversation_id
                    AND OLD.event_type IS NEW.event_type
                    AND OLD.subject_id IS NEW.subject_id
                    AND OLD.status IS NEW.status
                    AND OLD.payload_json IS NEW.payload_json
                    AND OLD.source_json IS NEW.source_json
                    AND OLD.content_sha256 IS NEW.content_sha256
                    AND OLD.created_at IS NEW.created_at
                    AND OLD.previous_hash IS NEW.previous_hash
                )
                OR (
                    OLD.event_type = 'objective.set'
                    AND NEW.status = 'tampered'
                )
            )
            BEGIN
                SELECT RAISE(ABORT, 'ARE continuity events are append-only');
            END
        """)

    # This altered trigger permits a targeted objective mutation while
    # preserving the legitimate note.record probe behavior.
    with pytest.raises(
        ContinuityError,
        match="differs from canonical definition",
    ):
        ContinuityStore(db_path)

    with sqlite3.connect(db_path) as db:
        status = db.execute(
            "SELECT status FROM events WHERE event_id=?",
            (event["event_id"],),
        ).fetchone()[0]

    assert status == "active"


def test_reopen_rejects_v2_database_without_wal_without_mutation(tmp_path):
    db_path = tmp_path / "v2-no-wal.sqlite3"

    store = ContinuityStore(db_path)
    project = store.create_project("WAL enforcement")
    store.record(project, "note.record", {"note": "preserve"})

    with sqlite3.connect(db_path) as conn:
        mode = conn.execute("PRAGMA journal_mode=DELETE").fetchone()[0]
        assert mode.lower() == "delete"

    before = _database_snapshot(db_path)

    with pytest.raises(
        ContinuityError,
        match="WAL|journal_mode",
    ):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)
    assert after == before


def test_v1_migration_rejects_wrong_existing_canonical_index_without_mutation(
    tmp_path,
):
    db_path = tmp_path / "v1-wrong-index.sqlite3"
    _create_v1_database(db_path)

    # Occupy a canonical v2 index name with an incorrect definition.
    # CREATE INDEX IF NOT EXISTS must not silently accept this collision.
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE INDEX idx_events_project_seq ON events(event_type)"
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)
    assert after == before


def test_v1_migration_preserves_conversations_events_and_autoincrement(tmp_path):
    from are.continuity import ContinuityStore

    db_path = tmp_path / "v1-preservation.sqlite3"
    _create_v1_database(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO conversations
        (conversation_id, project_id, model, started_at, metadata_json)
        VALUES (?, ?, ?, ?, ?)""",
        (
            "legacy-conversation",
            "rollback-project",
            "legacy-model",
            "2026-01-01T00:00:00+00:00",
            '{"origin":"v1"}',
        ),
    )
    conn.execute(
        "UPDATE events SET conversation_id=? WHERE event_id=?",
        ("legacy-conversation", "rollback-event"),
    )

    # Simulate a historical AUTOINCREMENT high-water mark above MAX(sequence).
    conn.execute(
        "UPDATE sqlite_sequence SET seq=900 WHERE name='events'"
    )
    conn.commit()
    conn.close()

    migrated = ContinuityStore(db_path)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row

    conversation = conn.execute(
        "SELECT * FROM conversations WHERE conversation_id=?",
        ("legacy-conversation",),
    ).fetchone()

    event = conn.execute(
        "SELECT * FROM events WHERE event_id=?",
        ("rollback-event",),
    ).fetchone()

    sequence_state = conn.execute(
        "SELECT seq FROM sqlite_sequence WHERE name='events'"
    ).fetchone()

    assert conversation is not None
    assert conversation["project_id"] == "rollback-project"
    assert conversation["model"] == "legacy-model"
    assert conversation["metadata_json"] == '{"origin":"v1"}'

    assert event is not None
    assert event["sequence"] == 1
    assert event["conversation_id"] == "legacy-conversation"
    assert event["event_id"] == "rollback-event"
    assert event["previous_hash"] == "GENESIS"
    assert len(event["event_hash"]) == 64

    assert sequence_state is not None
    assert sequence_state["seq"] >= 900

    conn.close()

    assert migrated.verify("rollback-project")["status"] == "VALID"

    migrated.record(
        "rollback-project",
        "note.record",
        {"origin": "after-migration"},
    )

    conn = sqlite3.connect(db_path)
    next_sequence = conn.execute(
        "SELECT MAX(sequence) FROM events"
    ).fetchone()[0]
    conn.close()

    assert next_sequence >= 901


def test_v1_migration_creates_and_enforces_all_canonical_foreign_keys(tmp_path):
    from are.continuity import ContinuityStore

    db_path = tmp_path / "v1-foreign-keys.sqlite3"
    _create_v1_database(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO conversations
        (conversation_id, project_id, model, started_at, metadata_json)
        VALUES (?, ?, ?, ?, ?)""",
        (
            "legacy-conversation",
            "rollback-project",
            None,
            "2026-01-01T00:00:00+00:00",
            "{}",
        ),
    )
    conn.execute(
        "UPDATE events SET conversation_id=? WHERE event_id=?",
        ("legacy-conversation", "rollback-event"),
    )
    conn.commit()
    conn.close()

    ContinuityStore(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys=ON")

    conversations_fk = conn.execute(
        "PRAGMA foreign_key_list(conversations)"
    ).fetchall()

    events_fk = conn.execute(
        "PRAGMA foreign_key_list(events)"
    ).fetchall()

    assert {
        (row[2], row[3], row[4])
        for row in conversations_fk
    } == {
        ("projects", "project_id", "project_id")
    }

    assert {
        (row[2], row[3], row[4])
        for row in events_fk
    } == {
        ("projects", "project_id", "project_id"),
        ("conversations", "conversation_id", "conversation_id"),
    }

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO conversations
            (conversation_id, project_id, model, started_at, metadata_json)
            VALUES (?, ?, ?, ?, ?)""",
            (
                "orphan-conversation",
                "missing-project",
                None,
                "2026-01-02T00:00:00+00:00",
                "{}",
            ),
        )

    event_values = (
        "orphan-event",
        None,
        "missing-project",
        None,
        "note.record",
        None,
        "active",
        "{}",
        "{}",
        "0" * 64,
        "2026-01-02T00:00:00+00:00",
        "GENESIS",
        "0" * 64,
    )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO events
            (event_id, idempotency_key, project_id, conversation_id,
             event_type, subject_id, status, payload_json, source_json,
             content_sha256, created_at, previous_hash, event_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            event_values,
        )

    event_values_bad_conversation = (
        "orphan-conversation-event",
        None,
        "rollback-project",
        "missing-conversation",
        "note.record",
        None,
        "active",
        "{}",
        "{}",
        "0" * 64,
        "2026-01-02T00:00:00+00:00",
        "GENESIS",
        "0" * 64,
    )

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            """INSERT INTO events
            (event_id, idempotency_key, project_id, conversation_id,
             event_type, subject_id, status, payload_json, source_json,
             content_sha256, created_at, previous_hash, event_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            event_values_bad_conversation,
        )

    conn.rollback()
    conn.close()


def test_v1_migration_rejects_orphan_rows_without_mutation(tmp_path):
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v1-orphan.sqlite3"
    _create_v1_database(db_path)

    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO events
        (event_id, project_id, event_type, status, payload_json,
         source_json, content_sha256, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            "orphan-event",
            "project-does-not-exist",
            "note.record",
            "active",
            "{}",
            "{}",
            "0" * 64,
            "2026-01-01T00:00:02+00:00",
        ),
    )
    conn.commit()
    conn.close()

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)
    assert after == before

# B8-E62 ADVERSARIAL SCHEMA TESTS

# B8-E62 ADVERSARIAL SCHEMA TESTS

def test_v1_migration_rejects_invalid_json_without_mutation(tmp_path):
    import sqlite3
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v1-invalid-json.sqlite3"
    _create_v1_database(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE events SET payload_json=? WHERE event_id=?",
            ("{invalid-json", "rollback-event"),
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    assert _database_snapshot(db_path) == before


def test_v1_migration_rejects_wrong_content_hash_without_mutation(tmp_path):
    import sqlite3
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v1-invalid-content-hash.sqlite3"
    _create_v1_database(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE events SET content_sha256=? WHERE event_id=?",
            ("0" * 64, "rollback-event"),
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    assert _database_snapshot(db_path) == before


def _replace_projects_table_for_adversarial_test(db_path, ddl):
    import sqlite3

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys=OFF")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(ddl)
        conn.execute("""
            INSERT INTO projects_adversarial
                (project_id, name, created_at)
            SELECT project_id, name, created_at
            FROM projects
        """)
        conn.execute("DROP TABLE projects")
        conn.execute(
            "ALTER TABLE projects_adversarial RENAME TO projects"
        )
        conn.commit()
    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise
    finally:
        conn.close()


def test_v2_reopen_rejects_noncanonical_check_constraint_without_mutation(
    tmp_path,
):
    import sqlite3
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v2-extra-check.sqlite3"
    store = ContinuityStore(db_path)
    store.create_project("Check constraint adversary", project_id="check-project")

    _replace_projects_table_for_adversarial_test(
        db_path,
        """
        CREATE TABLE projects_adversarial (
            project_id TEXT PRIMARY KEY,
            name TEXT NOT NULL CHECK(name <> 'blocked'),
            created_at TEXT NOT NULL
        )
        """,
    )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    assert _database_snapshot(db_path) == before


def test_v2_reopen_rejects_noncanonical_collation_without_mutation(tmp_path):
    import sqlite3
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v2-nocase-collation.sqlite3"
    store = ContinuityStore(db_path)
    store.create_project("Collation adversary", project_id="collation-project")

    _replace_projects_table_for_adversarial_test(
        db_path,
        """
        CREATE TABLE projects_adversarial (
            project_id TEXT COLLATE NOCASE PRIMARY KEY,
            name TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """,
    )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    assert _database_snapshot(db_path) == before


def test_v2_reopen_rejects_noncanonical_index_direction_without_mutation(
    tmp_path,
):
    import sqlite3
    from are.continuity import ContinuityStore, ContinuityError

    db_path = tmp_path / "v2-desc-index.sqlite3"
    store = ContinuityStore(db_path)
    store.create_project("Index adversary", project_id="index-project")
    store.record(
        "index-project",
        "note.record",
        {"note": "preserve"},
    )

    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP INDEX idx_events_project_seq")
        conn.execute(
            "CREATE INDEX idx_events_project_seq "
            "ON events(project_id DESC, sequence ASC)"
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    assert _database_snapshot(db_path) == before



@pytest.mark.parametrize(
    ("column", "invalid_json"),
    [
        ("payload_json", '{"value":NaN}'),
        ("source_json", '{"origin":Infinity}'),
    ],
)
def test_verify_rejects_nonstandard_json_even_when_hashes_match(
    tmp_path, column, invalid_json
):
    import hashlib
    from are.continuity.store import _event_material, _sha

    store, project = make_store(tmp_path)
    store.record(
        project,
        "note.record",
        {"value": "original"},
        source={"origin": "user"},
    )

    assert column in {"payload_json", "source_json"}

    with sqlite3.connect(store.database) as db:
        db.row_factory = sqlite3.Row
        db.execute("DROP TRIGGER events_no_update")

        row = dict(
            db.execute(
                "SELECT * FROM events WHERE project_id=?",
                (project,),
            ).fetchone()
        )

        row[column] = invalid_json

        if column == "payload_json":
            row["content_sha256"] = hashlib.sha256(
                invalid_json.encode("utf-8")
            ).hexdigest()

        row["event_hash"] = _sha(_event_material(row))

        db.execute(
            """
            UPDATE events
            SET payload_json=?,
                source_json=?,
                content_sha256=?,
                event_hash=?
            WHERE event_id=?
            """,
            (
                row["payload_json"],
                row["source_json"],
                row["content_sha256"],
                row["event_hash"],
                row["event_id"],
            ),
        )

    result = store.verify(project)

    assert result["status"] == "INVALID"
    assert result["events_checked"] == 1
    assert any(
        "Invalid strict JSON at sequence 1" in error
        for error in result["errors"]
    )
    assert not any(
        "Payload hash mismatch" in error
        or "Event hash mismatch" in error
        for error in result["errors"]
    )


# E101-B2 — WAL activation failure must not commit an invalid v2 state.

def test_empty_database_wal_failure_does_not_commit_v2_schema(
    tmp_path, monkeypatch
):
    db_path = tmp_path / "empty-wal-failure.sqlite3"

    def fail_wal(self, conn):
        raise ContinuityError("INJECTED_WAL_FAILURE")

    monkeypatch.setattr(
        ContinuityStore,
        "_enable_wal",
        fail_wal,
        raising=False,
    )

    with pytest.raises(ContinuityError, match="INJECTED_WAL_FAILURE"):
        ContinuityStore(db_path)

    with sqlite3.connect(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
            if not row[0].startswith("sqlite_")
        }
        version_table = conn.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE type='table' AND name='schema_meta'"
        ).fetchone()

    assert tables == set()
    assert version_table is None


def test_v1_wal_failure_preserves_legacy_database(
    tmp_path, monkeypatch
):
    db_path = tmp_path / "v1-wal-failure.sqlite3"
    _create_v1_database(db_path)

    before = _database_snapshot(db_path)

    def fail_wal(self, conn):
        raise ContinuityError("INJECTED_WAL_FAILURE")

    monkeypatch.setattr(
        ContinuityStore,
        "_enable_wal",
        fail_wal,
        raising=False,
    )

    with pytest.raises(ContinuityError, match="INJECTED_WAL_FAILURE"):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after == before


def test_v1_migration_failure_after_wal_preserves_legacy_data(
    tmp_path, monkeypatch
):
    db_path = tmp_path / "v1-migration-failure-after-wal.sqlite3"
    _create_v1_database(db_path)

    before = _database_snapshot(db_path)

    def fail_trigger_creation(conn):
        raise RuntimeError("INJECTED_MIGRATION_FAILURE_AFTER_WAL")

    monkeypatch.setattr(
        ContinuityStore,
        "_create_event_triggers",
        staticmethod(fail_trigger_creation),
    )

    with pytest.raises(
        RuntimeError,
        match="INJECTED_MIGRATION_FAILURE_AFTER_WAL",
    ):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after[0] == before[0]
    assert after[1] == before[1]
    assert after[3] == before[3]
    assert after[2].lower() == "wal"


def test_v1_migration_rejects_orphan_conversation_without_mutation(
    tmp_path,
):
    db_path = tmp_path / "v1-orphan-conversation.sqlite3"
    _create_v1_database(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO conversations
                (conversation_id, project_id, model, started_at, metadata_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "orphan-conversation",
                "missing-project",
                None,
                "2026-01-01T00:00:00+00:00",
                "{}",
            ),
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after == before


def test_v1_migration_rejects_orphan_event_conversation_without_mutation(
    tmp_path,
):
    db_path = tmp_path / "v1-orphan-event-conversation.sqlite3"
    _create_v1_database(db_path)

    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "UPDATE events SET conversation_id=? WHERE event_id=?",
            ("missing-conversation", "rollback-event"),
        )

    before = _database_snapshot(db_path)

    with pytest.raises(ContinuityError):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    assert after == before


def test_v1_external_writer_between_prevalidation_and_wal_is_rejected_after_wal_switch(
    tmp_path, monkeypatch
):
    """Characterize an external writer in the validation-to-WAL window."""
    db_path = tmp_path / "v1-external-writer-race.sqlite3"
    _create_v1_database(db_path)

    before = _database_snapshot(db_path)
    assert before[2].lower() == "delete"

    original_enable_wal = ContinuityStore._enable_wal

    def inject_external_writer_before_wal(self, conn):
        # This connection deliberately ignores ARKI's .init.lock.
        external = sqlite3.connect(db_path, timeout=5)
        try:
            external.execute(
                """
                INSERT INTO conversations
                    (conversation_id, project_id, model, started_at, metadata_json)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    "external-orphan-conversation",
                    "missing-external-project",
                    None,
                    "2026-01-02T00:00:00+00:00",
                    "{}",
                ),
            )
            external.commit()
        finally:
            external.close()

        # Continue with the real WAL activation.
        original_enable_wal(self, conn)

    monkeypatch.setattr(
        ContinuityStore,
        "_enable_wal",
        inject_external_writer_before_wal,
    )

    with pytest.raises(
        ContinuityError,
        match="orphan reference in conversations.project_id",
    ):
        ContinuityStore(db_path)

    after = _database_snapshot(db_path)

    # The second validation rejects migration, but WAL has already changed.
    assert after[2].lower() == "wal"

    with sqlite3.connect(db_path) as conn:
        orphan = conn.execute(
            """
            SELECT conversation_id, project_id
            FROM conversations
            WHERE conversation_id='external-orphan-conversation'
            """
        ).fetchone()

    assert orphan == (
        "external-orphan-conversation",
        "missing-external-project",
    )


def test_multiprocess_initializers_serialize_v1_migration(tmp_path, monkeypatch):
    import multiprocessing

    context = multiprocessing.get_context("fork")
    db_path = str(tmp_path / "multiprocess-v1-migration.sqlite3")

    _create_v1_database(db_path)

    # Add a historical conversation and bind the legacy event to it.
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO conversations
                (conversation_id, project_id, model, started_at, metadata_json)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "migration-conversation",
                "rollback-project",
                "legacy-model",
                "2026-01-01T00:00:00+00:00",
                '{"origin":"multiprocess-v1"}',
            ),
        )
        conn.execute(
            "UPDATE events SET conversation_id=? WHERE event_id=?",
            ("migration-conversation", "rollback-event"),
        )
        conn.execute(
            "UPDATE sqlite_sequence SET seq=900 WHERE name='events'"
        )

    migration_count = context.Value("i", 0)
    original_migrate = ContinuityStore._migrate_v1

    def counted_migrate(self, conn, prepared):
        with migration_count.get_lock():
            migration_count.value += 1
        return original_migrate(self, conn, prepared)

    monkeypatch.setattr(
        ContinuityStore,
        "_migrate_v1",
        counted_migrate,
    )

    workers = 2
    barrier = context.Barrier(workers)
    result_queue = context.Queue()

    def initialize_worker(database, worker_barrier, output_queue):
        try:
            worker_barrier.wait(timeout=20)
            store = ContinuityStore(database)
            verification = store.verify("rollback-project")
            output_queue.put(("OK", verification["status"]))
        except Exception as exc:
            output_queue.put(("ERROR", repr(exc)))

    processes = [
        context.Process(
            target=initialize_worker,
            args=(db_path, barrier, result_queue),
        )
        for _ in range(workers)
    ]

    for process in processes:
        process.start()

    for process in processes:
        process.join(timeout=45)

    for process in processes:
        if process.is_alive():
            process.terminate()
            process.join()
            raise AssertionError("Concurrent v1 migration worker timed out")

    results = [result_queue.get(timeout=10) for _ in range(workers)]

    assert all(process.exitcode == 0 for process in processes)
    assert all(result == ("OK", "VALID") for result in results), results

    # Exactly one process must execute the v1 migration.
    assert migration_count.value == 1

    # A third access must reopen and validate the migrated v2 database.
    reopened = ContinuityStore(db_path)
    assert reopened.verify("rollback-project")["status"] == "VALID"

    with sqlite3.connect(db_path) as conn:
        version = conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchone()[0]
        journal_mode = conn.execute("PRAGMA journal_mode").fetchone()[0]

        project_count = conn.execute(
            "SELECT COUNT(*) FROM projects WHERE project_id='rollback-project'"
        ).fetchone()[0]
        conversation = conn.execute(
            """
            SELECT project_id, model, metadata_json
            FROM conversations
            WHERE conversation_id='migration-conversation'
            """
        ).fetchone()
        event = conn.execute(
            """
            SELECT event_id, project_id, conversation_id,
                   sequence, previous_hash, length(event_hash)
            FROM events
            WHERE event_id='rollback-event'
            """
        ).fetchone()
        event_count = conn.execute(
            "SELECT COUNT(*) FROM events"
        ).fetchone()[0]
        sequence_state = conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='events'"
        ).fetchone()

    assert version == "2"
    assert journal_mode.lower() == "wal"
    assert project_count == 1
    assert conversation == (
        "rollback-project",
        "legacy-model",
        '{"origin":"multiprocess-v1"}',
    )
    assert event == (
        "rollback-event",
        "rollback-project",
        "migration-conversation",
        1,
        "GENESIS",
        64,
    )
    assert event_count == 1
    assert sequence_state is not None
    assert sequence_state[0] >= 900

    # New writes must continue above the preserved historical high-water mark.
    reopened.record(
        "rollback-project",
        "note.record",
        {"origin": "after-concurrent-migration"},
    )

    with sqlite3.connect(db_path) as conn:
        next_sequence = conn.execute(
            "SELECT MAX(sequence) FROM events"
        ).fetchone()[0]

    assert next_sequence >= 901
    assert reopened.verify("rollback-project")["status"] == "VALID"
