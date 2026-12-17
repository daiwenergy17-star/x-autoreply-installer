"""WS-02.1 additive SQLite schema migration.

This module never runs automatically. The caller must provide an explicit
database path and invoke migrate_ws021_schema().
"""

import sqlite3
from pathlib import Path


MIGRATION_VERSION = "WS-02.1"
REQUIRED_LEGACY_TABLES = {
    "task_queue",
    "approval_requests",
}

SCHEMA_SQL = (
    """
    CREATE TABLE agent_tasks (
        task_id TEXT PRIMARY KEY,
        contract_version TEXT NOT NULL,
        parent_task_id TEXT,
        objective TEXT NOT NULL,
        task_category TEXT NOT NULL,
        priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 10),
        risk_level INTEGER NOT NULL CHECK(risk_level BETWEEN 0 AND 10),
        requester TEXT NOT NULL,
        assigned_agent TEXT,
        required_capabilities_json TEXT NOT NULL,
        context_json TEXT NOT NULL,
        constraints_json TEXT NOT NULL,
        provenance_json TEXT NOT NULL,
        execution_context_json TEXT,
        execution_context_sha256 TEXT,
        state TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        legacy_task_id INTEGER UNIQUE,
        FOREIGN KEY(parent_task_id)
            REFERENCES agent_tasks(task_id),
        FOREIGN KEY(legacy_task_id)
            REFERENCES task_queue(task_id)
    )
    """,
    """
    CREATE TABLE agent_task_events (
        event_id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL,
        event_type TEXT NOT NULL,
        actor TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY(task_id)
            REFERENCES agent_tasks(task_id)
            ON DELETE RESTRICT
    )
    """,
    """
    CREATE TABLE agent_event_outbox (
        outbox_id INTEGER PRIMARY KEY AUTOINCREMENT,
        message_id TEXT NOT NULL UNIQUE,
        event_json TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING'
            CHECK(status IN ('PENDING', 'PUBLISHED', 'FAILED')),
        attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
        next_attempt_at TEXT,
        last_error TEXT,
        created_at TEXT NOT NULL,
        published_at TEXT
    )
    """,
    """
    CREATE INDEX idx_agent_tasks_state
    ON agent_tasks(state, updated_at)
    """,
    """
    CREATE INDEX idx_agent_task_events_task
    ON agent_task_events(task_id, created_at)
    """,
    """
    CREATE INDEX idx_agent_event_outbox_pending
    ON agent_event_outbox(status, next_attempt_at, outbox_id)
    """,
    """
    CREATE TABLE agent_task_approval_bindings (
        request_id INTEGER PRIMARY KEY,
        agent_task_id TEXT NOT NULL UNIQUE,
        bound_at TEXT NOT NULL,
        consumed_at TEXT,
        consumed_by TEXT,
        CHECK (
            (consumed_at IS NULL AND consumed_by IS NULL)
            OR
            (consumed_at IS NOT NULL AND consumed_by IS NOT NULL)
        ),
        FOREIGN KEY(request_id)
            REFERENCES approval_requests(request_id)
            ON DELETE RESTRICT,
        FOREIGN KEY(agent_task_id)
            REFERENCES agent_tasks(task_id)
            ON DELETE RESTRICT
    )
    """,
    """
    CREATE TRIGGER trg_ws021_binding_insert_guard
    BEFORE INSERT ON agent_task_approval_bindings
    BEGIN
        SELECT CASE
            WHEN NOT EXISTS (
                SELECT 1 FROM approval_requests
                WHERE request_id = NEW.request_id
                  AND status = 'PENDING'
                  AND agent_task_id IS NULL
            )
            THEN RAISE(ABORT, 'Approval must be PENDING and unbound')
        END;
    END
    """,
    """
    CREATE TRIGGER trg_ws021_binding_insert_projection
    AFTER INSERT ON agent_task_approval_bindings
    BEGIN
        UPDATE approval_requests
        SET agent_task_id = NEW.agent_task_id
        WHERE request_id = NEW.request_id;
    END
    """,
    """
    CREATE TRIGGER trg_ws021_projection_guard
    BEFORE UPDATE OF agent_task_id ON approval_requests
    WHEN (
        NEW.agent_task_id IS NOT (
            SELECT agent_task_id
            FROM agent_task_approval_bindings
            WHERE request_id = OLD.request_id
        )
    )
    BEGIN
        SELECT RAISE(ABORT, 'Approval Task projection mismatch');
    END
    """,
    """
    CREATE TRIGGER trg_ws021_binding_identity_immutable
    BEFORE UPDATE OF request_id, agent_task_id
    ON agent_task_approval_bindings
    BEGIN
        SELECT RAISE(ABORT, 'Approval binding identity is immutable');
    END
    """,
    """
    CREATE TRIGGER trg_ws021_binding_no_delete
    BEFORE DELETE ON agent_task_approval_bindings
    BEGIN
        SELECT RAISE(ABORT, 'Approval binding cannot be deleted');
    END
    """,
    """
    CREATE TRIGGER trg_ws021_consumption_no_reset
    BEFORE UPDATE OF consumed_at, consumed_by
    ON agent_task_approval_bindings
    WHEN OLD.consumed_at IS NOT NULL
     AND (
        NEW.consumed_at IS NOT OLD.consumed_at
        OR NEW.consumed_by IS NOT OLD.consumed_by
     )
    BEGIN
        SELECT RAISE(ABORT, 'Consumed approval cannot be reset or changed');
    END
    """,
    """
    CREATE TRIGGER trg_ws021_consumption_requires_approval
    BEFORE UPDATE OF consumed_at ON agent_task_approval_bindings
    WHEN OLD.consumed_at IS NULL
     AND NEW.consumed_at IS NOT NULL
     AND (
        SELECT status FROM approval_requests
        WHERE request_id = NEW.request_id
     ) <> 'APPROVED'
    BEGIN
        SELECT RAISE(ABORT, 'Approval must be APPROVED before consumption');
    END
    """,
    """
    CREATE TRIGGER trg_ws021_approval_status_no_reset
    BEFORE UPDATE OF status ON approval_requests
    WHEN NEW.status = 'PENDING'
     AND OLD.status <> 'PENDING'
     AND EXISTS (
        SELECT 1 FROM agent_task_approval_bindings
        WHERE request_id = OLD.request_id
     )
    BEGIN
        SELECT RAISE(ABORT, 'Bound approval status cannot return to PENDING');
    END
    """,
)


def _table_exists(conn, table_name):
    row = conn.execute(
        "SELECT 1 FROM sqlite_master "
        "WHERE type='table' AND name=?",
        (table_name,),
    ).fetchone()
    return row is not None


def migrate_ws021_schema(db_path: str) -> dict:
    """Apply WS-02.1 migration to the explicitly supplied database."""

    if not isinstance(db_path, str) or not db_path.strip():
        raise ValueError("An explicit database path is required")

    path = Path(db_path).expanduser().resolve()

    if not path.is_file():
        raise FileNotFoundError(
            f"Database does not exist; refusing to create a new DB: {path}"
        )

    conn = sqlite3.connect(str(path), timeout=15.0)

    try:
        conn.execute("PRAGMA foreign_keys=ON")

        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise RuntimeError("SQLite foreign keys could not be enabled")

        conn.execute("BEGIN IMMEDIATE")

        missing = [
            name for name in REQUIRED_LEGACY_TABLES
            if not _table_exists(conn, name)
        ]
        if missing:
            raise RuntimeError(
                f"Missing required legacy tables: {sorted(missing)}"
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version TEXT PRIMARY KEY,
                applied_at TEXT NOT NULL
            )
            """
        )

        already_applied = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE version=?",
            (MIGRATION_VERSION,),
        ).fetchone()

        if already_applied:
            conn.rollback()
            return {
                "version": MIGRATION_VERSION,
                "status": "ALREADY_APPLIED",
                "database": str(path),
            }

        existing_new_tables = [
            name for name in (
                "agent_tasks",
                "agent_task_events",
                "agent_event_outbox",
                "agent_task_approval_bindings",
            )
            if _table_exists(conn, name)
        ]
        if existing_new_tables:
            raise RuntimeError(
                "Untracked WS-02.1 tables already exist: "
                f"{sorted(existing_new_tables)}"
            )

        approval_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(approval_requests)"
            ).fetchall()
        }
        if "agent_task_id" in approval_columns:
            raise RuntimeError(
                "approval_requests.agent_task_id exists without "
                "a recorded WS-02.1 migration"
            )

        for statement in SCHEMA_SQL:
            conn.execute(statement)

        conn.execute(
            "ALTER TABLE approval_requests "
            "ADD COLUMN agent_task_id TEXT"
        )

        conn.execute(
            "CREATE TRIGGER trg_ws021_approval_insert_projection_guard "
            "BEFORE INSERT ON approval_requests "
            "WHEN NEW.agent_task_id IS NOT NULL "
            "BEGIN "
            "SELECT RAISE(ABORT, 'Approval task binding must use binding table'); "
            "END"
        )

        conn.execute(
            "CREATE TRIGGER trg_ws021_consumed_approval_status_immutable "
            "BEFORE UPDATE OF status ON approval_requests "
            "WHEN EXISTS ("
            "SELECT 1 FROM agent_task_approval_bindings "
            "WHERE request_id = OLD.request_id "
            "AND consumed_at IS NOT NULL"
            ") "
            "AND NEW.status <> OLD.status "
            "BEGIN "
            "SELECT RAISE(ABORT, 'Consumed approval status is immutable'); "
            "END"
        )


        conn.execute(
            "CREATE INDEX idx_approval_requests_agent_task "
            "ON approval_requests(agent_task_id)"
        )

        conn.execute(
            "INSERT INTO schema_migrations(version, applied_at) "
            "VALUES (?, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))",
            (MIGRATION_VERSION,),
        )

        violations = conn.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()
        if violations:
            raise RuntimeError(
                f"Foreign key check failed: {violations[:10]}"
            )

        conn.commit()

        return {
            "version": MIGRATION_VERSION,
            "status": "APPLIED",
            "database": str(path),
            "tables": [
                "agent_tasks",
                "agent_task_events",
                "agent_event_outbox",
                "agent_task_approval_bindings",
            ],
            "approval_binding_column": "agent_task_id",
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()
