from __future__ import annotations

import hashlib
import fcntl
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


def _strict_json_loads(value: Any, field: str) -> Any:
    if not isinstance(value, str):
        raise ContinuityError(
            f"CONTINUITY_INTEGRITY_FAILURE: {field} must be a JSON string"
        )

    def reject_constant(token: str) -> None:
        raise ValueError(f"Non-standard JSON constant: {token}")

    try:
        return json.loads(value, parse_constant=reject_constant)
    except (json.JSONDecodeError, TypeError, ValueError) as exc:
        raise ContinuityError(
            f"CONTINUITY_INTEGRITY_FAILURE: invalid strict JSON in {field}"
        ) from exc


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

    @staticmethod
    def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
        return {
            row["name"]
            for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }

    @staticmethod
    def _verify_project_rows(rows: list[sqlite3.Row]) -> list[str]:
        errors: list[str] = []
        heads: dict[str, str] = {}

        for raw in rows:
            row = dict(raw)
            project_id = row.get("project_id")
            sequence = row.get("sequence")
            previous = heads.get(project_id, "GENESIS")

            if row.get("previous_hash") != previous:
                errors.append(
                    f"Broken predecessor link at sequence {sequence}"
                )

            payload_json = row.get("payload_json")
            source_json = row.get("source_json")

            try:
                _strict_json_loads(
                    payload_json, f"events.payload_json[{sequence}]"
                )
                _strict_json_loads(
                    source_json, f"events.source_json[{sequence}]"
                )
            except ContinuityError:
                errors.append(f"Invalid strict JSON at sequence {sequence}")

            if not isinstance(payload_json, str):
                errors.append(f"Invalid payload at sequence {sequence}")
            elif _sha(payload_json) != row.get("content_sha256"):
                errors.append(f"Payload hash mismatch at sequence {sequence}")

            try:
                expected = _sha(_event_material(row))
            except (KeyError, TypeError, ValueError):
                expected = None

            if expected != row.get("event_hash"):
                errors.append(f"Event hash mismatch at sequence {sequence}")

            heads[project_id] = row.get("event_hash")

        return errors

    @staticmethod
    def _create_indexes(conn: sqlite3.Connection) -> None:
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_project_seq "
            "ON events(project_id, sequence)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_events_project_subject "
            "ON events(project_id, event_type, subject_id, sequence)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_conversations_project "
            "ON conversations(project_id, started_at)"
        )

    @staticmethod
    def _create_event_triggers(conn: sqlite3.Connection) -> None:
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

    def _enable_wal(self, conn: sqlite3.Connection) -> None:
        """Enable WAL outside any active transaction and verify the result."""
        if conn.in_transaction:
            raise ContinuityError(
                "CONTINUITY_STORAGE_FAILURE: WAL cannot be enabled "
                "inside an active transaction"
            )

        try:
            row = conn.execute("PRAGMA journal_mode=WAL").fetchone()
            journal_mode = row[0] if row else None
        except sqlite3.DatabaseError as exc:
            raise ContinuityError(
                f"CONTINUITY_STORAGE_FAILURE: could not enable WAL: {exc}"
            ) from exc

        if str(journal_mode).lower() != "wal":
            raise ContinuityError(
                "CONTINUITY_STORAGE_FAILURE: "
                f"could not enable WAL (journal_mode={journal_mode!r})"
            )

    def _validate_v1_references(self, conn: sqlite3.Connection) -> None:
        """Reject every v1 orphan before any journal-mode or schema mutation."""
        checks = (
            (
                "conversations.project_id",
                """
                SELECT c.conversation_id
                FROM conversations AS c
                LEFT JOIN projects AS p ON p.project_id = c.project_id
                WHERE p.project_id IS NULL
                LIMIT 1
                """,
            ),
            (
                "events.project_id",
                """
                SELECT e.event_id
                FROM events AS e
                LEFT JOIN projects AS p ON p.project_id = e.project_id
                WHERE p.project_id IS NULL
                LIMIT 1
                """,
            ),
            (
                "events.conversation_id",
                """
                SELECT e.event_id
                FROM events AS e
                LEFT JOIN conversations AS c
                    ON c.conversation_id = e.conversation_id
                WHERE e.conversation_id IS NOT NULL
                  AND c.conversation_id IS NULL
                LIMIT 1
                """,
            ),
        )

        for relation, query in checks:
            orphan = conn.execute(query).fetchone()
            if orphan is not None:
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: "
                    f"orphan reference in {relation}: {orphan[0]!r}"
                )

    def _prepare_v1_migration(
        self, conn: sqlite3.Connection
    ) -> dict[str, Any]:
        """Validate and prepare v1 migration data without mutating the database."""
        expected_tables = {
            "schema_meta": {"key", "value"},
            "projects": {"project_id", "name", "created_at"},
            "conversations": {
                "conversation_id", "project_id", "model",
                "started_at", "metadata_json",
            },
            "events": {
                "sequence", "event_id", "idempotency_key", "project_id",
                "conversation_id", "event_type", "subject_id", "status",
                "payload_json", "source_json", "content_sha256", "created_at",
            },
        }

        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
            if not row["name"].startswith("sqlite_")
        }

        if tables != set(expected_tables):
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: v1 database has unexpected tables"
            )

        for table, required in expected_tables.items():
            if self._table_columns(conn, table) != required:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: unsupported v1 layout in {table}"
                )

        version_rows = conn.execute(
            "SELECT value FROM schema_meta WHERE key='schema_version'"
        ).fetchall()
        if len(version_rows) != 1 or version_rows[0]["value"] != "1":
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: v1 schema version changed"
            )

        unexpected_objects = conn.execute(
            "SELECT type,name FROM sqlite_master "
            "WHERE name NOT LIKE 'sqlite_%' "
            "AND type IN ('index','view','trigger') "
            "ORDER BY type,name"
        ).fetchall()

        if unexpected_objects:
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: unsupported v1 schema objects "
                f"{[(row['type'], row['name']) for row in unexpected_objects]!r}"
            )

        self._validate_v1_references(conn)

        sequence_row = conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='events'"
        ).fetchone()
        historical_sequence = (
            int(sequence_row["seq"]) if sequence_row is not None else 0
        )

        conversation_rows = conn.execute(
            "SELECT conversation_id,project_id,model,started_at,metadata_json "
            "FROM conversations ORDER BY conversation_id"
        ).fetchall()

        event_rows = conn.execute(
            "SELECT sequence,event_id,idempotency_key,project_id,"
            "conversation_id,event_type,subject_id,status,payload_json,"
            "source_json,content_sha256,created_at "
            "FROM events ORDER BY project_id,sequence"
        ).fetchall()

        for row in conversation_rows:
            _strict_json_loads(
                row["metadata_json"],
                f"conversations.metadata_json[{row['conversation_id']}]",
            )

        for row in event_rows:
            sequence = row["sequence"]
            payload_json = row["payload_json"]

            _strict_json_loads(
                payload_json, f"events.payload_json[{sequence}]"
            )
            _strict_json_loads(
                row["source_json"], f"events.source_json[{sequence}]"
            )

            if not isinstance(payload_json, str):
                raise ContinuityError(
                    f"CONTINUITY_INTEGRITY_FAILURE: invalid payload "
                    f"at sequence {sequence}"
                )

            if _sha(payload_json) != row["content_sha256"]:
                raise ContinuityError(
                    f"CONTINUITY_INTEGRITY_FAILURE: payload hash mismatch "
                    f"at sequence {sequence}"
                )

        migrated_events = []
        heads: dict[str, str] = {}

        for raw in event_rows:
            row = dict(raw)
            previous = heads.get(row["project_id"], "GENESIS")
            row["previous_hash"] = previous
            row["event_hash"] = _sha(_event_material(row))
            heads[row["project_id"]] = row["event_hash"]
            migrated_events.append(row)

        return {
            "historical_sequence": historical_sequence,
            "conversation_rows": conversation_rows,
            "migrated_events": migrated_events,
        }

    def _create_v2_schema(self, conn: sqlite3.Connection) -> None:
        """Create the canonical v2 schema inside the caller's transaction."""
        conn.execute("""
            CREATE TABLE schema_meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE projects (
                project_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE conversations (
                conversation_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(project_id),
                model TEXT,
                started_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
        """)
        conn.execute("""
            CREATE TABLE events (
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
            )
        """)
        self._create_indexes(conn)
        self._create_event_triggers(conn)
        conn.execute(
            "INSERT INTO schema_meta(key,value) VALUES('schema_version',?)",
            (str(SCHEMA_VERSION),),
        )

    def _migrate_v1(
        self, conn: sqlite3.Connection, prepared: dict[str, Any]
    ) -> None:
        """Apply the prepared v1-to-v2 migration inside one writer transaction."""
        if not conn.in_transaction:
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: migration requires an active transaction"
            )

        conversation_rows = prepared["conversation_rows"]
        migrated_events = prepared["migrated_events"]
        historical_sequence = prepared["historical_sequence"]

        conn.execute("""
            CREATE TABLE conversations_v2 (
                conversation_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(project_id),
                model TEXT,
                started_at TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            )
        """)

        for row in conversation_rows:
            conn.execute(
                "INSERT INTO conversations_v2 "
                "(conversation_id,project_id,model,started_at,metadata_json) "
                "VALUES (?,?,?,?,?)",
                tuple(row),
            )

        conn.execute("""
            CREATE TABLE events_v2 (
                sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL UNIQUE,
                idempotency_key TEXT UNIQUE,
                project_id TEXT NOT NULL REFERENCES projects(project_id),
                conversation_id TEXT REFERENCES conversations_v2(conversation_id),
                event_type TEXT NOT NULL,
                subject_id TEXT,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                source_json TEXT NOT NULL,
                content_sha256 TEXT NOT NULL,
                created_at TEXT NOT NULL,
                previous_hash TEXT NOT NULL DEFAULT 'GENESIS',
                event_hash TEXT NOT NULL DEFAULT ''
            )
        """)

        for row in migrated_events:
            conn.execute(
                """INSERT INTO events_v2
                (sequence,event_id,idempotency_key,project_id,conversation_id,
                 event_type,subject_id,status,payload_json,source_json,
                 content_sha256,created_at,previous_hash,event_hash)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    row["sequence"],
                    row["event_id"],
                    row["idempotency_key"],
                    row["project_id"],
                    row["conversation_id"],
                    row["event_type"],
                    row["subject_id"],
                    row["status"],
                    row["payload_json"],
                    row["source_json"],
                    row["content_sha256"],
                    row["created_at"],
                    row["previous_hash"],
                    row["event_hash"],
                ),
            )

        # Replace legacy tables only after both v2 copies are populated.
        conn.execute("DROP TABLE events")
        conn.execute("DROP TABLE conversations")
        conn.execute(
            "ALTER TABLE conversations_v2 RENAME TO conversations"
        )
        conn.execute("ALTER TABLE events_v2 RENAME TO events")

        current_sequence = conn.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='events'"
        ).fetchone()
        current_value = (
            int(current_sequence["seq"]) if current_sequence is not None else 0
        )
        restored_sequence = max(historical_sequence, current_value)

        if current_sequence is None:
            conn.execute(
                "INSERT INTO sqlite_sequence(name,seq) VALUES('events',?)",
                (restored_sequence,),
            )
        else:
            conn.execute(
                "UPDATE sqlite_sequence SET seq=? WHERE name='events'",
                (restored_sequence,),
            )

        self._create_indexes(conn)
        self._create_event_triggers(conn)

        conn.execute(
            "UPDATE schema_meta SET value=? WHERE key='schema_version'",
            (str(SCHEMA_VERSION),),
        )

        foreign_key_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if foreign_key_errors:
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: foreign-key violations "
                f"during v1 migration: "
                f"{[tuple(row) for row in foreign_key_errors]!r}"
            )

        self._validate_v2_schema(conn)

    def _validate_v2_schema(self, conn: sqlite3.Connection) -> None:
        # Canonical v2 schema contract. Values follow SQLite PRAGMA semantics.
        expected_columns = {
            "schema_meta": [
                ("key", "TEXT", 0, None, 1, 0),
                ("value", "TEXT", 1, None, 0, 0),
            ],
            "projects": [
                ("project_id", "TEXT", 0, None, 1, 0),
                ("name", "TEXT", 1, None, 0, 0),
                ("created_at", "TEXT", 1, None, 0, 0),
            ],
            "conversations": [
                ("conversation_id", "TEXT", 0, None, 1, 0),
                ("project_id", "TEXT", 1, None, 0, 0),
                ("model", "TEXT", 0, None, 0, 0),
                ("started_at", "TEXT", 1, None, 0, 0),
                ("metadata_json", "TEXT", 1, "'{}'", 0, 0),
            ],
            "events": [
                ("sequence", "INTEGER", 0, None, 1, 0),
                ("event_id", "TEXT", 1, None, 0, 0),
                ("idempotency_key", "TEXT", 0, None, 0, 0),
                ("project_id", "TEXT", 1, None, 0, 0),
                ("conversation_id", "TEXT", 0, None, 0, 0),
                ("event_type", "TEXT", 1, None, 0, 0),
                ("subject_id", "TEXT", 0, None, 0, 0),
                ("status", "TEXT", 1, None, 0, 0),
                ("payload_json", "TEXT", 1, None, 0, 0),
                ("source_json", "TEXT", 1, None, 0, 0),
                ("content_sha256", "TEXT", 1, None, 0, 0),
                ("created_at", "TEXT", 1, None, 0, 0),
                ("previous_hash", "TEXT", 1, "'GENESIS'", 0, 0),
                ("event_hash", "TEXT", 1, "''", 0, 0),
            ],
        }

        expected_objects = {
            ("table", "schema_meta"),
            ("table", "projects"),
            ("table", "conversations"),
            ("table", "events"),
            ("index", "idx_conversations_project"),
            ("index", "idx_events_project_seq"),
            ("index", "idx_events_project_subject"),
            ("trigger", "events_no_update"),
            ("trigger", "events_no_delete"),
        }

        actual_objects = {
            (row["type"], row["name"])
            for row in conn.execute(
                "SELECT type,name FROM sqlite_master "
                "WHERE name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }

        if actual_objects != expected_objects:
            unexpected = sorted(actual_objects - expected_objects)
            missing = sorted(expected_objects - actual_objects)
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: SQLite object set differs "
                f"(unexpected={unexpected}, missing={missing})"
            )

        # Exact column metadata, including hidden/generated-column status.
        for table, expected in expected_columns.items():
            actual = [
                (
                    row["name"],
                    str(row["type"]).upper(),
                    int(row["notnull"]),
                    row["dflt_value"],
                    int(row["pk"]),
                    int(row["hidden"]),
                )
                for row in conn.execute(
                    f'PRAGMA table_xinfo("{table}")'
                ).fetchall()
            ]

            if actual != expected:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: column contract differs in {table}; "
                    f"actual={actual!r}"
                )

        # Compare normalized canonical DDL. This detects CHECK constraints,
        # declared collations and other table-level alterations that
        # table_xinfo cannot expose.
        expected_table_sql = {
            "schema_meta": (
                "CREATE TABLE schema_meta ("
                "key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            ),
            "projects": (
                "CREATE TABLE projects ("
                "project_id TEXT PRIMARY KEY, name TEXT NOT NULL, "
                "created_at TEXT NOT NULL)"
            ),
            "conversations": (
                "CREATE TABLE conversations ("
                "conversation_id TEXT PRIMARY KEY, "
                "project_id TEXT NOT NULL REFERENCES projects(project_id), "
                "model TEXT, started_at TEXT NOT NULL, "
                "metadata_json TEXT NOT NULL DEFAULT '{}')"
            ),
            "events": (
                "CREATE TABLE events ("
                "sequence INTEGER PRIMARY KEY AUTOINCREMENT, "
                "event_id TEXT NOT NULL UNIQUE, idempotency_key TEXT UNIQUE, "
                "project_id TEXT NOT NULL REFERENCES projects(project_id), "
                "conversation_id TEXT REFERENCES conversations(conversation_id), "
                "event_type TEXT NOT NULL, subject_id TEXT, status TEXT NOT NULL, "
                "payload_json TEXT NOT NULL, source_json TEXT NOT NULL, "
                "content_sha256 TEXT NOT NULL, created_at TEXT NOT NULL, "
                "previous_hash TEXT NOT NULL DEFAULT 'GENESIS', "
                "event_hash TEXT NOT NULL DEFAULT '')"
            ),
        }

        def normalize_ddl(sql: str | None) -> str:
            """Normalize SQLite DDL formatting and identifier quoting only."""
            source = sql or ""
            tokens = []
            index = 0

            while index < len(source):
                char = source[index]

                if char.isspace():
                    index += 1
                    continue

                if char == "'":
                    end = index + 1
                    while end < len(source):
                        if source[end] == "'":
                            if end + 1 < len(source) and source[end + 1] == "'":
                                end += 2
                                continue
                            end += 1
                            break
                        end += 1
                    else:
                        raise ContinuityError(
                            "CONTINUITY_SCHEMA_FAILURE: unterminated SQL string"
                        )

                    tokens.append(("literal", source[index:end]))
                    index = end
                    continue

                if char == '"':
                    end = index + 1
                    identifier = []
                    while end < len(source):
                        if source[end] == '"':
                            if end + 1 < len(source) and source[end + 1] == '"':
                                identifier.append('"')
                                end += 2
                                continue
                            end += 1
                            break
                        identifier.append(source[end])
                        end += 1
                    else:
                        raise ContinuityError(
                            "CONTINUITY_SCHEMA_FAILURE: unterminated SQL identifier"
                        )

                    tokens.append(("identifier", "".join(identifier)))
                    index = end
                    continue

                if char.isalnum() or char == "_":
                    end = index + 1
                    while end < len(source) and (
                        source[end].isalnum() or source[end] in "_$"
                    ):
                        end += 1
                    tokens.append(("word", source[index:end].casefold()))
                    index = end
                    continue

                tokens.append(("symbol", char))
                index += 1

            normalized = []
            for kind, value in tokens:
                if kind == "literal":
                    normalized.append(("literal", value))
                elif kind in ("identifier", "word"):
                    normalized.append(("identifier", value.casefold()))
                else:
                    normalized.append(("symbol", value))

            return repr(normalized)

        for table, expected_sql in expected_table_sql.items():
            row = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
                (table,),
            ).fetchone()

            if row is None or normalize_ddl(row["sql"]) != normalize_ddl(expected_sql):
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: noncanonical table DDL in {table}"
                )

        # Foreign keys: compare complete semantic definitions.
        expected_foreign_keys = {
            "schema_meta": [],
            "projects": [],
            "conversations": [
                ("projects", "project_id", "project_id",
                 "NO ACTION", "NO ACTION", "NONE"),
            ],
            "events": [
                ("projects", "project_id", "project_id",
                 "NO ACTION", "NO ACTION", "NONE"),
                ("conversations", "conversation_id", "conversation_id",
                 "NO ACTION", "NO ACTION", "NONE"),
            ],
        }

        for table, expected in expected_foreign_keys.items():
            actual = [
                (
                    row["table"],
                    row["from"],
                    row["to"],
                    str(row["on_update"]).upper(),
                    str(row["on_delete"]).upper(),
                    str(row["match"]).upper(),
                )
                for row in conn.execute(
                    f'PRAGMA foreign_key_list("{table}")'
                ).fetchall()
            ]
            if sorted(actual) != sorted(expected):
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: foreign-key contract differs in {table}; "
                    f"actual={actual!r}"
                )

        # Explicit indexes: exact name, origin, uniqueness, partial flag,
        # and ordered key columns. Auxiliary rowid entries are excluded.
        expected_indexes = {
            "idx_conversations_project": (
                "conversations", ("project_id", "started_at")
            ),
            "idx_events_project_seq": (
                "events", ("project_id", "sequence")
            ),
            "idx_events_project_subject": (
                "events", ("project_id", "event_type", "subject_id", "sequence")
            ),
        }

        actual_explicit = set()

        for table in expected_columns:
            for index in conn.execute(
                f'PRAGMA index_list("{table}")'
            ).fetchall():
                if index["origin"] == "c":
                    actual_explicit.add(index["name"])

        if actual_explicit != set(expected_indexes):
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: explicit index set differs "
                f"(actual={sorted(actual_explicit)!r})"
            )

        for name, (table, expected_columns_order) in expected_indexes.items():
            index_rows = conn.execute(
                f'PRAGMA index_list("{table}")'
            ).fetchall()
            matches = [row for row in index_rows if row["name"] == name]

            if len(matches) != 1:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: index {name} is missing or ambiguous"
                )

            index = matches[0]
            if int(index["unique"]) != 0 or index["origin"] != "c" or int(index["partial"]) != 0:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: index properties differ for {name}"
                )

            index_details = conn.execute(
                f'PRAGMA index_xinfo("{name}")'
            ).fetchall()

            actual_signature = tuple(
                (
                    row["name"],
                    int(row["desc"]),
                    str(row["coll"]).upper(),
                )
                for row in index_details
                if int(row["key"]) == 1
            )

            expected_signature = tuple(
                (column, 0, "BINARY")
                for column in expected_columns_order
            )

            if actual_signature != expected_signature:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: index definition differs for {name}; "
                    f"actual={actual_signature!r}"
                )

        # SQLite autoindexes implement PK/UNIQUE constraints. Their generated
        # names are intentionally ignored; origin and indexed columns matter.
        expected_auto = {
            "schema_meta": {("pk", (("key", 0, "BINARY"),))},
            "projects": {("pk", (("project_id", 0, "BINARY"),))},
            "conversations": {
                ("pk", (("conversation_id", 0, "BINARY"),))
            },
            "events": {
                ("u", (("event_id", 0, "BINARY"),)),
                ("u", (("idempotency_key", 0, "BINARY"),)),
            },
        }

        for table, expected in expected_auto.items():
            actual = set()

            for index in conn.execute(
                f'PRAGMA index_list("{table}")'
            ).fetchall():
                if index["origin"] not in {"pk", "u"}:
                    continue

                if int(index["unique"]) != 1 or int(index["partial"]) != 0:
                    raise ContinuityError(
                        f"CONTINUITY_SCHEMA_FAILURE: invalid autoindex properties "
                        f"in {table}: {index['name']}"
                    )

                details = conn.execute(
                    f'PRAGMA index_xinfo("{index["name"]}")'
                ).fetchall()

                signature = tuple(
                    (
                        row["name"],
                        int(row["desc"]),
                        str(row["coll"]).upper(),
                    )
                    for row in details
                    if int(row["key"]) == 1
                )
                actual.add((index["origin"], signature))

            if actual != expected:
                raise ContinuityError(
                    f"CONTINUITY_SCHEMA_FAILURE: primary/unique constraints differ "
                    f"in {table}; actual={actual!r}"
                )

        foreign_key_errors = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if foreign_key_errors:
            raise ContinuityError(
                "CONTINUITY_INTEGRITY_FAILURE: foreign_key_check failed"
            )

        triggers = {
            row["name"]: row["sql"] or ""
            for row in conn.execute(
                "SELECT name,sql FROM sqlite_master "
                "WHERE type='trigger' AND tbl_name='events'"
            ).fetchall()
        }

        # Build the authoritative trigger definitions using the same
        # factory used for schema creation and migration. Compare the stored
        # SQL exactly; behavioral probes alone cannot detect every bypass.
        canonical_conn = sqlite3.connect(":memory:")
        canonical_conn.row_factory = sqlite3.Row
        try:
            canonical_conn.execute("""
                CREATE TABLE events (
                    sequence INTEGER,
                    event_id TEXT,
                    idempotency_key TEXT,
                    project_id TEXT,
                    conversation_id TEXT,
                    event_type TEXT,
                    subject_id TEXT,
                    status TEXT,
                    payload_json TEXT,
                    source_json TEXT,
                    content_sha256 TEXT,
                    created_at TEXT,
                    previous_hash TEXT,
                    event_hash TEXT
                )
            """)
            self._create_event_triggers(canonical_conn)

            canonical_triggers = {
                row["name"]: row["sql"] or ""
                for row in canonical_conn.execute(
                    "SELECT name,sql FROM sqlite_master "
                    "WHERE type='trigger' AND tbl_name='events'"
                ).fetchall()
            }
        finally:
            canonical_conn.close()

        if set(triggers) != set(canonical_triggers):
            raise ContinuityError(
                "CONTINUITY_SCHEMA_FAILURE: trigger set differs from canonical definitions"
            )

        for trigger_name, canonical_sql in canonical_triggers.items():
            if triggers[trigger_name].strip() != canonical_sql.strip():
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: "
                    f"trigger {trigger_name} differs from canonical definition"
                )

        # Validate trigger behavior, not merely SQL substrings.
        # The SAVEPOINT guarantees that probe rows never persist.
        conn.execute("SAVEPOINT are_trigger_validation")
        try:
            probe_project = "ARE_TRIGGER_PROBE_PROJECT"
            probe_event = "ARE_TRIGGER_PROBE_EVENT"

            conn.execute(
                "INSERT INTO projects(project_id,name,created_at) VALUES(?,?,?)",
                (probe_project, "Trigger validation probe", _now()),
            )

            payload_json = "{}"
            conn.execute(
                """INSERT INTO events
                (event_id,idempotency_key,project_id,conversation_id,event_type,
                 subject_id,status,payload_json,source_json,content_sha256,
                 created_at,previous_hash,event_hash)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    probe_event,
                    "ARE_TRIGGER_PROBE_IDEMPOTENCY",
                    probe_project,
                    None,
                    "note.record",
                    None,
                    "recorded",
                    payload_json,
                    "{}",
                    _sha(payload_json),
                    _now(),
                    "GENESIS",
                    "PENDING",
                ),
            )

            # The only permitted UPDATE is finalizing the pending hash.
            try:
                conn.execute(
                    "UPDATE events SET event_hash=? WHERE event_id=?",
                    ("ARE_TRIGGER_PROBE_FINAL_HASH", probe_event),
                )
            except sqlite3.IntegrityError as exc:
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: trigger blocks legitimate PENDING finalization"
                ) from exc

            # Any subsequent mutation of a finalized event must be rejected.
            try:
                conn.execute(
                    "UPDATE events SET status='tampered' WHERE event_id=?",
                    (probe_event,),
                )
            except sqlite3.IntegrityError:
                pass
            else:
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: append-only UPDATE protection is ineffective"
                )

            try:
                conn.execute(
                    "DELETE FROM events WHERE event_id=?",
                    (probe_event,),
                )
            except sqlite3.IntegrityError:
                pass
            else:
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: append-only DELETE protection is ineffective"
                )
        finally:
            conn.execute("ROLLBACK TO SAVEPOINT are_trigger_validation")
            conn.execute("RELEASE SAVEPOINT are_trigger_validation")

    def _initialize(self) -> None:
        # Serialize initializers sharing the same database path.
        # flock is released automatically if the process exits or crashes.
        lock_path = self.database.resolve().with_name(
            self.database.resolve().name + ".init.lock"
        )

        with lock_path.open("a+") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                self._initialize_locked()
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    def _initialize_locked(self) -> None:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")

            try:
                tables = {
                    row["name"]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                    if not row["name"].startswith("sqlite_")
                }

                if not tables:
                    conn.execute("COMMIT")
                    self._enable_wal(conn)

                    conn.execute("BEGIN IMMEDIATE")
                    try:
                        current_tables = {
                            row["name"]
                            for row in conn.execute(
                                "SELECT name FROM sqlite_master WHERE type='table'"
                            ).fetchall()
                            if not row["name"].startswith("sqlite_")
                        }
                        if current_tables:
                            raise ContinuityError(
                                "CONTINUITY_SCHEMA_FAILURE: database changed "
                                "during empty-database initialization"
                            )

                        self._create_v2_schema(conn)
                        self._validate_v2_schema(conn)
                        conn.execute("COMMIT")
                    except Exception:
                        if conn.in_transaction:
                            conn.execute("ROLLBACK")
                        raise
                    return

                if "schema_meta" not in tables:
                    raise ContinuityError(
                        "CONTINUITY_SCHEMA_FAILURE: existing database has no schema_meta"
                    )

                meta_columns = self._table_columns(conn, "schema_meta")
                if not {"key", "value"}.issubset(meta_columns):
                    raise ContinuityError(
                        "CONTINUITY_SCHEMA_FAILURE: invalid schema_meta structure"
                    )

                versions = conn.execute(
                    "SELECT value FROM schema_meta WHERE key='schema_version'"
                ).fetchall()
                if len(versions) != 1:
                    raise ContinuityError(
                        "CONTINUITY_SCHEMA_FAILURE: schema version is missing or ambiguous"
                    )

                version = versions[0]["value"]

                if version == str(SCHEMA_VERSION):
                    self._validate_v2_schema(conn)

                    rows = conn.execute(
                        "SELECT * FROM events ORDER BY project_id, sequence"
                    ).fetchall()
                    errors = self._verify_project_rows(rows)
                    if errors:
                        raise ContinuityError(
                            "CONTINUITY_INTEGRITY_FAILURE: "
                            + "; ".join(errors[:10])
                        )

                    journal_mode = conn.execute(
                        "PRAGMA journal_mode"
                    ).fetchone()[0]
                    if str(journal_mode).lower() != "wal":
                        raise ContinuityError(
                            "CONTINUITY_STORAGE_FAILURE: existing v2 database "
                            "is not in WAL mode "
                            f"(journal_mode={journal_mode!r})"
                        )

                    conn.execute("COMMIT")
                    return

                if version != "1":
                    raise ContinuityError(
                        "CONTINUITY_SCHEMA_FAILURE: "
                        f"unsupported schema version {version!r}"
                    )

                # Validate all v1 content before changing journal mode.
                self._prepare_v1_migration(conn)
                conn.execute("COMMIT")

            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

            self._enable_wal(conn)

            # Reclassify and revalidate after obtaining the writer reservation.
            conn.execute("BEGIN IMMEDIATE")
            try:
                prepared = self._prepare_v1_migration(conn)
                self._migrate_v1(conn, prepared)
                conn.execute("COMMIT")
            except sqlite3.IntegrityError as exc:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise ContinuityError(
                    "CONTINUITY_SCHEMA_FAILURE: "
                    f"v1 migration violated a database constraint: {exc}"
                ) from exc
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
            try:
                # Verification and packet reconstruction share one SQLite snapshot.
                conn.execute("BEGIN")

                project = conn.execute(
                    "SELECT * FROM projects WHERE project_id=?",
                    (project_id,),
                ).fetchone()

                if not project:
                    raise ContinuityError(f"Unknown project: {project_id}")

                rows = conn.execute(
                    "SELECT * FROM events WHERE project_id=? ORDER BY sequence",
                    (project_id,),
                ).fetchall()

                errors = self._verify_project_rows(rows)
                if errors:
                    raise ContinuityError(
                        "CONTINUITY_INTEGRITY_FAILURE: "
                        + "; ".join(errors[:10])
                    )

                all_events = [self._row_event(row) for row in rows]

                # record() guarantees object payloads and sources.
                # Recovery must reject rows that violate that data contract.
                for event in all_events:
                    if (
                        not isinstance(event["payload"], dict)
                        or not isinstance(event["source"], dict)
                    ):
                        raise ContinuityError(
                            "CONTINUITY_INTEGRITY_FAILURE: "
                            f"Invalid event payload/source object at "
                            f"sequence {event['sequence']}"
                        )

                objectives: dict[str, dict[str, Any]] = {}
                decisions: dict[str, dict[str, Any]] = {}

                for ev in all_events:
                    et = ev["event_type"]
                    sid = ev["subject_id"] or ev["event_id"]
                    status = ev["status"]

                    if et in {"objective.set", "decision.record"}:
                        target = objectives if et == "objective.set" else decisions
                        if status in ACTIVE_STATUSES:
                            target[sid] = ev
                        elif status in TERMINAL_STATUSES:
                            target.pop(sid, None)

                    elif et in {"objective.supersede", "decision.supersede"}:
                        target = objectives if et == "objective.supersede" else decisions

                        old = ev["payload"].get("supersedes_subject_id")
                        if old:
                            target.pop(old, None)

                        new = ev["payload"].get("replacement")
                        new_id = ev["payload"].get("new_subject_id")
                        if isinstance(new, dict) and new_id:
                            target[new_id] = {
                                **ev,
                                "subject_id": new_id,
                                "payload": new,
                            }

                recent = all_events[-recent_limit:] if recent_limit else []
                chain_head = all_events[-1]["event_hash"] if all_events else "GENESIS"

                packet = {
                    "schema": "ARE_CONTINUITY_PACKET_0.2",
                    "project": {
                        "project_id": project_id,
                        "name": project["name"],
                    },
                    "current_objectives": list(objectives.values()),
                    "active_decisions": list(decisions.values()),
                    "recent_events": recent,
                    "event_count": len(all_events),
                    "latest_sequence": (
                        all_events[-1]["sequence"] if all_events else 0
                    ),
                    "chain_head": chain_head,
                    "generated_at": _now(),
                    "policy": {
                        "source_of_truth": "append_only_event_ledger",
                        "model_generated_updates_require_validation": True,
                        "unknown_information_must_remain_unknown": True,
                    },
                }

                conn.execute("COMMIT")
                return packet

            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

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
            try:
                conn.execute("BEGIN")

                project = conn.execute(
                    "SELECT 1 FROM projects WHERE project_id=?",
                    (project_id,),
                ).fetchone()

                if project is None:
                    raise ContinuityError(
                        f"Unknown project: {project_id}"
                    )

                rows = conn.execute(
                    "SELECT * FROM events WHERE project_id=? ORDER BY sequence",
                    (project_id,),
                ).fetchall()

                errors = self._verify_project_rows(rows)
                chain_head = (
                    rows[-1]["event_hash"] if rows else "GENESIS"
                )

                conn.execute("COMMIT")

            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

        return {
            "project_id": project_id,
            "events_checked": len(rows),
            "chain_head": chain_head,
            "errors": errors,
            "status": "VALID" if not errors else "INVALID",
            "assurance": (
                "HASH_CHAIN_AND_SQLITE_TRIGGERS_NOT_TAMPER_PROOF_AGAINST_DB_OWNER"
            ),
            "production_readiness": "NO_GREEN",
        }
