from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA_VERSION = 2
EVENT_TYPES = {
    "objective.set", "objective.supersede",
    "decision.record", "decision.supersede",
    "progress.record", "task.record", "evidence.attach",
    "session.checkpoint", "note.record",
}
ACTIVE_STATUSES = {"active", "accepted", "verified"}
TERMINAL_STATUSES = {"rejected", "superseded", "withdrawn", "completed"}


class ContinuityError(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _canonical(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _event_material(row: dict[str, Any]) -> str:
    # Sequence, predecessor hash and all immutable event attributes are committed.
    fields = {
        "sequence": row["sequence"],
        "event_id": row["event_id"],
        "idempotency_key": row["idempotency_key"],
        "project_id": row["project_id"],
        "conversation_id": row["conversation_id"],
        "event_type": row["event_type"],
        "subject_id": row["subject_id"],
        "status": row["status"],
        "payload_json": row["payload_json"],
        "source_json": row["source_json"],
        "created_at": row["created_at"],
        "previous_hash": row["previous_hash"],
    }
    return _canonical(fields)


class ContinuityStore:
    """Append-only, project-scoped continuity ledger with per-project hash chains."""

    def __init__(self, database: str | Path):
        self.database = Path(database).expanduser()
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.database), timeout=30, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA synchronous=FULL")
        try:
            yield conn
        finally:
            conn.close()

    def _initialize(self) -> None:
        with self._connect() as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            # sqlite3.executescript() commits any pending transaction first.
            # Create base tables before opening the explicit migration transaction.
            conn.executescript("""
                    CREATE TABLE IF NOT EXISTS schema_meta (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS projects (
                        project_id TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS conversations (
                        conversation_id TEXT PRIMARY KEY,
                        project_id TEXT NOT NULL REFERENCES projects(project_id),
                        model TEXT,
                        started_at TEXT NOT NULL,
                        metadata_json TEXT NOT NULL DEFAULT '{}'
                    );
                    CREATE TABLE IF NOT EXISTS events (
                        sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                        event_id TEXT NOT NULL UNIQUE,
                        idempotency_key TEXT UNIQUE,
                        project_id TEXT NOT NULL REFERENCES projects(project_id),
                        conversation_id TEXT REFERENCES conversations(conversation_id),
                        event_type TEXT NOT NULL,
                        subject_id TEXT,
                        status TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        source_json TEXT NOT NULL,
                        content_sha256 TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        previous_hash TEXT NOT NULL DEFAULT 'GENESIS',
                        event_hash TEXT NOT NULL DEFAULT ''
                    );
                    CREATE INDEX IF NOT EXISTS idx_events_project_seq
                        ON events(project_id, sequence);
                    CREATE INDEX IF NOT EXISTS idx_events_project_subject
                        ON events(project_id, event_type, subject_id, sequence);
                    CREATE INDEX IF NOT EXISTS idx_conversations_project
                        ON conversations(project_id, started_at);
                """)
            conn.execute("BEGIN IMMEDIATE")
            try:
                # Temporarily remove guards only inside the schema-maintenance transaction.
                conn.execute("DROP TRIGGER IF EXISTS events_no_update")
                conn.execute("DROP TRIGGER IF EXISTS events_no_delete")
                cols = {r["name"] for r in conn.execute("PRAGMA table_info(events)")}
                if "previous_hash" not in cols:
                    conn.execute("ALTER TABLE events ADD COLUMN previous_hash TEXT NOT NULL DEFAULT 'GENESIS'")
                if "event_hash" not in cols:
                    conn.execute("ALTER TABLE events ADD COLUMN event_hash TEXT NOT NULL DEFAULT ''")

                # Backfill v1 databases in deterministic global sequence order.
                rows = conn.execute("SELECT * FROM events ORDER BY project_id, sequence").fetchall()
                heads: dict[str, str] = {}
                for raw in rows:
                    row = dict(raw)
                    previous = heads.get(row["project_id"], "GENESIS")
                    row["previous_hash"] = previous
                    row["event_hash"] = _sha(_event_material(row))
                    conn.execute(
                        "UPDATE events SET previous_hash=?, event_hash=? WHERE sequence=?",
                        (row["previous_hash"], row["event_hash"], row["sequence"]),
                    )
                    heads[row["project_id"]] = row["event_hash"]

                conn.execute(
                    "INSERT INTO schema_meta(key,value) VALUES('schema_version',?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (str(SCHEMA_VERSION),),
                )
                # SQLite triggers make the event ledger append-only through this DB interface.
                conn.execute("DROP TRIGGER IF EXISTS events_no_update")
                conn.execute("DROP TRIGGER IF EXISTS events_no_delete")
                conn.execute("""
                    CREATE TRIGGER events_no_update
                    BEFORE UPDATE ON events
                    WHEN NOT (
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
                    BEGIN
                        SELECT RAISE(ABORT, 'ARE continuity events are append-only');
                    END
                """)
                conn.execute("""
                    CREATE TRIGGER events_no_delete
                    BEFORE DELETE ON events
                    BEGIN
                        SELECT RAISE(ABORT, 'ARE continuity events are append-only');
                    END
                """)
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def create_project(self, name: str, project_id: str | None = None) -> str:
        if not isinstance(name, str) or not name.strip():
            raise ContinuityError("Project name is required")
        pid = project_id or str(uuid.uuid4())
        with self._connect() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(
                    "INSERT INTO projects(project_id,name,created_at) VALUES(?,?,?)",
                    (pid, name.strip(), _now()),
                )
                conn.execute("COMMIT")
            except sqlite3.IntegrityError as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise ContinuityError(f"Project already exists or invalid: {pid}") from exc
        return pid

    def list_projects(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT project_id,name,created_at FROM projects ORDER BY created_at"
            ).fetchall()
        return [dict(r) for r in rows]

    def start_conversation(
        self, project_id: str, model: str | None = None,
        metadata: dict[str, Any] | None = None,
        conversation_id: str | None = None,
    ) -> str:
        cid = conversation_id or str(uuid.uuid4())
        with self._connect() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute("SELECT 1 FROM projects WHERE project_id=?", (project_id,)).fetchone():
                    raise ContinuityError(f"Unknown project: {project_id}")
                conn.execute(
                    "INSERT INTO conversations VALUES(?,?,?,?,?)",
                    (cid, project_id, model, _now(), _canonical(metadata or {})),
                )
                conn.execute("COMMIT")
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
        return cid

    @staticmethod
    def _row_event(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "sequence": row["sequence"], "event_id": row["event_id"],
            "idempotency_key": row["idempotency_key"], "project_id": row["project_id"],
            "conversation_id": row["conversation_id"], "event_type": row["event_type"],
            "subject_id": row["subject_id"], "status": row["status"],
            "payload": json.loads(row["payload_json"]), "source": json.loads(row["source_json"]),
            "content_sha256": row["content_sha256"], "previous_hash": row["previous_hash"],
            "event_hash": row["event_hash"], "created_at": row["created_at"],
        }

    def record(
        self, project_id: str, event_type: str, payload: dict[str, Any], *,
        conversation_id: str | None = None, subject_id: str | None = None,
        status: str = "recorded", source: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        if event_type not in EVENT_TYPES:
            raise ContinuityError(f"Unsupported event type: {event_type}")
        if not isinstance(payload, dict) or not payload:
            raise ContinuityError("Payload must be a non-empty object")
        if not isinstance(status, str) or not status.strip():
            raise ContinuityError("Status is required")
        if source is not None and not isinstance(source, dict):
            raise ContinuityError("Source must be an object")
        try:
            payload_json, source_json = _canonical(payload), _canonical(source or {})
        except (TypeError, ValueError) as exc:
            raise ContinuityError(f"Payload/source is not canonical JSON: {exc}") from exc
        content_hash = _sha(payload_json)
        created_at, event_id = _now(), str(uuid.uuid4())

        with self._connect() as conn:
            try:
                conn.execute("BEGIN IMMEDIATE")
                if not conn.execute("SELECT 1 FROM projects WHERE project_id=?", (project_id,)).fetchone():
                    raise ContinuityError(f"Unknown project: {project_id}")
                if conversation_id and not conn.execute(
                    "SELECT 1 FROM conversations WHERE conversation_id=? AND project_id=?",
                    (conversation_id, project_id),
                ).fetchone():
                    raise ContinuityError("Conversation does not belong to this project")

                if idempotency_key:
                    prior = conn.execute(
                        "SELECT * FROM events WHERE idempotency_key=?", (idempotency_key,)
                    ).fetchone()
                    if prior:
                        same = (
                            prior["project_id"] == project_id
                            and prior["event_type"] == event_type
                            and prior["subject_id"] == subject_id
                            and prior["status"] == status
                            and prior["payload_json"] == payload_json
                            and prior["source_json"] == source_json
                            and prior["conversation_id"] == conversation_id
                        )
                        if not same:
                            raise ContinuityError("Idempotency key reused with different event data")
                        conn.execute("COMMIT")
                        return self._row_event(prior)

                head = conn.execute(
                    "SELECT event_hash FROM events WHERE project_id=? ORDER BY sequence DESC LIMIT 1",
                    (project_id,),
                ).fetchone()
                previous_hash = head["event_hash"] if head else "GENESIS"
                conn.execute(
                    """INSERT INTO events
                    (event_id,idempotency_key,project_id,conversation_id,event_type,
                     subject_id,status,payload_json,source_json,content_sha256,
                     created_at,previous_hash,event_hash)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (event_id,idempotency_key,project_id,conversation_id,event_type,
                     subject_id,status,payload_json,source_json,content_hash,
                     created_at,previous_hash,"PENDING"),
                )
                row = dict(conn.execute(
                    "SELECT * FROM events WHERE event_id=?", (event_id,)
                ).fetchone())
                row["event_hash"] = _sha(_event_material(row))
                conn.execute(
                    "UPDATE events SET event_hash=? WHERE event_id=?",
                    (row["event_hash"], event_id),
                )
                saved = conn.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
                conn.execute("COMMIT")
                return self._row_event(saved)
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def events(self, project_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or limit < 1 or limit > 10000:
            raise ContinuityError("limit must be an integer between 1 and 10000")
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE project_id=? ORDER BY sequence DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [self._row_event(r) for r in reversed(rows)]

    def conversation_exists(
        self, project_id: str, conversation_id: str
    ) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM conversations "
                "WHERE project_id=? AND conversation_id=?",
                (project_id, conversation_id),
            ).fetchone()
        return row is not None

    def conversation_events(
        self,
        project_id: str,
        conversation_id: str,
        *,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10000:
            raise ContinuityError(
                "limit must be an integer between 1 and 10000"
            )

        with self._connect() as conn:
            known = conn.execute(
                "SELECT 1 FROM conversations "
                "WHERE project_id=? AND conversation_id=?",
                (project_id, conversation_id),
            ).fetchone()

            if not known:
                raise ContinuityError(
                    "Conversation does not belong to this project"
                )

            rows = conn.execute(
                "SELECT * FROM events "
                "WHERE project_id=? AND conversation_id=? "
                "ORDER BY sequence DESC LIMIT ?",
                (project_id, conversation_id, limit),
            ).fetchall()

        return [self._row_event(row) for row in reversed(rows)]

    def resume_packet(self, project_id: str, *, recent_limit: int = 30) -> dict[str, Any]:
        if recent_limit < 0 or recent_limit > 1000:
            raise ContinuityError("recent_limit must be between 0 and 1000")
        with self._connect() as conn:
            project = conn.execute("SELECT * FROM projects WHERE project_id=?", (project_id,)).fetchone()
            if not project:
                raise ContinuityError(f"Unknown project: {project_id}")
            rows = conn.execute("SELECT * FROM events WHERE project_id=? ORDER BY sequence", (project_id,)).fetchall()
        all_events = [self._row_event(r) for r in rows]
        objectives: dict[str, dict[str, Any]] = {}
        decisions: dict[str, dict[str, Any]] = {}
        for ev in all_events:
            et, sid, st = ev["event_type"], ev["subject_id"] or ev["event_id"], ev["status"]
            if et in {"objective.set", "decision.record"}:
                target = objectives if et == "objective.set" else decisions
                if st in ACTIVE_STATUSES:
                    target[sid] = ev
                elif st in TERMINAL_STATUSES:
                    target.pop(sid, None)
            elif et in {"objective.supersede", "decision.supersede"}:
                target = objectives if et == "objective.supersede" else decisions
                old = ev["payload"].get("supersedes_subject_id")
                if old:
                    target.pop(old, None)
                new = ev["payload"].get("replacement")
                new_id = ev["payload"].get("new_subject_id")
                if isinstance(new, dict) and new_id:
                    target[new_id] = {**ev, "subject_id": new_id, "payload": new}
        recent = all_events[-recent_limit:] if recent_limit else []
        chain_head = all_events[-1]["event_hash"] if all_events else "GENESIS"
        return {
            "schema": "ARE_CONTINUITY_PACKET_0.2",
            "project": {"project_id": project_id, "name": project["name"]},
            "current_objectives": list(objectives.values()),
            "active_decisions": list(decisions.values()),
            "recent_events": recent,
            "event_count": len(all_events),
            "latest_sequence": all_events[-1]["sequence"] if all_events else 0,
            "chain_head": chain_head,
            "generated_at": _now(),
            "policy": {
                "source_of_truth": "append_only_event_ledger",
                "model_generated_updates_require_validation": True,
                "unknown_information_must_remain_unknown": True,
            },
        }

    def verified_conversation_events(
        self,
        project_id: str,
        conversation_id: str,
        *,
        limit: int = 40,
    ) -> dict[str, Any]:
        """Verify the complete project chain and retrieve conversation events
        from one SQLite read snapshot. Any integrity failure rejects recovery.
        """
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 10000:
            raise ContinuityError("limit must be an integer between 1 and 10000")

        with self._connect() as conn:
            try:
                # Pin one SQLite snapshot for both verification and retrieval.
                conn.execute("BEGIN")

                if not conn.execute(
                    "SELECT 1 FROM projects WHERE project_id=?",
                    (project_id,),
                ).fetchone():
                    raise ContinuityError(f"Unknown project: {project_id}")

                if not conn.execute(
                    "SELECT 1 FROM conversations "
                    "WHERE project_id=? AND conversation_id=?",
                    (project_id, conversation_id),
                ).fetchone():
                    raise ContinuityError(
                        "Conversation does not belong to this project"
                    )

                project_rows = conn.execute(
                    "SELECT * FROM events WHERE project_id=? ORDER BY sequence",
                    (project_id,),
                ).fetchall()

                errors: list[str] = []
                previous = "GENESIS"

                for raw in project_rows:
                    row = dict(raw)

                    if row["previous_hash"] != previous:
                        errors.append(
                            f"Broken predecessor link at sequence {row['sequence']}"
                        )

                    if _sha(row["payload_json"]) != row["content_sha256"]:
                        errors.append(
                            f"Payload hash mismatch at sequence {row['sequence']}"
                        )

                    try:
                        json.loads(row["payload_json"])
                        json.loads(row["source_json"])
                    except (json.JSONDecodeError, TypeError):
                        errors.append(
                            f"Invalid JSON at sequence {row['sequence']}"
                        )

                    try:
                        expected = _sha(_event_material(row))
                    except (KeyError, TypeError, ValueError):
                        expected = None

                    if expected != row["event_hash"]:
                        errors.append(
                            f"Event hash mismatch at sequence {row['sequence']}"
                        )

                    previous = row["event_hash"]

                verification = {
                    "project_id": project_id,
                    "events_checked": len(project_rows),
                    "chain_head": previous,
                    "errors": errors,
                    "status": "VALID" if not errors else "INVALID",
                    "assurance": (
                        "HASH_CHAIN_AND_SQLITE_TRIGGERS_"
                        "NOT_TAMPER_PROOF_AGAINST_DB_OWNER"
                    ),
                    "production_readiness": "NO_GREEN",
                }

                if errors:
                    raise ContinuityError(
                        "CONTINUITY_INTEGRITY_FAILURE: "
                        + "; ".join(errors[:10])
                    )

                events_total = conn.execute(
                    "SELECT COUNT(*) FROM events "
                    "WHERE project_id=? AND conversation_id=?",
                    (project_id, conversation_id),
                ).fetchone()[0]

                conversation_rows = conn.execute(
                    "SELECT * FROM events "
                    "WHERE project_id=? AND conversation_id=? "
                    "ORDER BY sequence DESC LIMIT ?",
                    (project_id, conversation_id, limit),
                ).fetchall()

                events = [
                    self._row_event(row)
                    for row in reversed(conversation_rows)
                ]
                events_returned = len(events)
                events_truncated = events_total > events_returned

                conn.execute("COMMIT")

                return {
                    "verification": verification,
                    "events": events,
                    "events_total": events_total,
                    "events_returned": events_returned,
                    "events_truncated": events_truncated,
                    "recovery_status": (
                        "PARTIAL" if events_truncated else "VERIFIED"
                    ),
                    "snapshot_consistent": True,
                }

            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def verify(self, project_id: str) -> dict[str, Any]:
        with self._connect() as conn:
            if not conn.execute("SELECT 1 FROM projects WHERE project_id=?", (project_id,)).fetchone():
                raise ContinuityError(f"Unknown project: {project_id}")
            rows = conn.execute(
                "SELECT * FROM events WHERE project_id=? ORDER BY sequence", (project_id,)
            ).fetchall()
        errors, previous = [], "GENESIS"
        for raw in rows:
            row = dict(raw)
            if row["previous_hash"] != previous:
                errors.append(f"Broken predecessor link at sequence {row['sequence']}")
            if _sha(row["payload_json"]) != row["content_sha256"]:
                errors.append(f"Payload hash mismatch at sequence {row['sequence']}")
            try:
                json.loads(row["payload_json"])
                json.loads(row["source_json"])
            except json.JSONDecodeError:
                errors.append(f"Invalid JSON at sequence {row['sequence']}")
            expected = _sha(_event_material(row))
            if expected != row["event_hash"]:
                errors.append(f"Event hash mismatch at sequence {row['sequence']}")
            previous = row["event_hash"]
        return {
            "project_id": project_id, "events_checked": len(rows),
            "chain_head": previous, "errors": errors,
            "status": "VALID" if not errors else "INVALID",
            "assurance": "HASH_CHAIN_AND_SQLITE_TRIGGERS_NOT_TAMPER_PROOF_AGAINST_DB_OWNER",
            "production_readiness": "NO_GREEN",
        }
