"""Transactional persistence for WS-02.1 Task Contracts."""

import json
import sqlite3
import uuid
from pathlib import Path

from THOTH_KHEPRI_X.contracts.task_contract import (
    TaskContract,
    ContractValidationError,
)


class TaskRepositoryError(Exception):
    """Base exception for task persistence errors."""


class TaskRepository:
    """Persist Task, initial Event and Outbox atomically."""

    def __init__(self, db_path: str):
        if not isinstance(db_path, str) or not db_path.strip():
            raise ValueError("An explicit database path is required")

        self.db_path = Path(db_path).expanduser().resolve()

        if not self.db_path.is_file():
            raise FileNotFoundError(
                f"Database does not exist; refusing to create: {self.db_path}"
            )

    def _connect(self):
        if not self.db_path.is_file():
            raise FileNotFoundError(
                f"Database no longer exists: {self.db_path}"
            )

        conn = sqlite3.connect(
            self.db_path.as_uri() + "?mode=rw",
            uri=True,
            timeout=15.0,
        )

        try:
            conn.execute("PRAGMA foreign_keys=ON")
            enabled = conn.execute(
                "PRAGMA foreign_keys"
            ).fetchone()[0]

            if enabled != 1:
                raise TaskRepositoryError(
                    "SQLite foreign keys could not be enabled"
                )

            try:
                migration = conn.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = ?",
                    ("WS-02.1",),
                ).fetchone()
            except sqlite3.Error as exc:
                raise TaskRepositoryError(
                    "Required WS-02.1 migration record is missing or unreadable"
                ) from exc

            if migration is None:
                raise TaskRepositoryError(
                    "Database does not have required migration WS-02.1"
                )

            return conn
        except Exception:
            conn.close()
            raise

    @staticmethod
    def _json(value):
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

    def create_task(
        self,
        task: TaskContract,
        *,
        legacy_task_id: int | None = None,
    ) -> dict:
        """Create a Task and its TASK_CREATED Event/Outbox atomically."""

        if not isinstance(task, TaskContract):
            raise TypeError("task must be a TaskContract instance")

        # Revalidate the complete payload before persistence.
        validated = TaskContract.from_dict(task.to_dict())

        if validated.state != "CREATED":
            raise ContractValidationError(
                "New persisted tasks must start in CREATED state"
            )

        if legacy_task_id is not None:
            if (
                isinstance(legacy_task_id, bool)
                or not isinstance(legacy_task_id, int)
                or legacy_task_id <= 0
            ):
                raise ValueError(
                    "legacy_task_id must be a positive integer or None"
                )

        task_data = validated.to_dict()

        event_id = str(uuid.uuid4())
        message_id = event_id
        event_type = "TASK_CREATED"
        actor = validated.requester
        created_at = validated.created_at

        payload = {
            "contract_version": validated.contract_version,
            "state": validated.state,
        }

        event = {
            "event_id": event_id,
            "task_id": validated.task_id,
            "event_type": event_type,
            "actor": actor,
            "payload": payload,
            "created_at": created_at,
        }

        event_json = self._json(event)

        conn = self._connect()

        try:
            conn.execute("BEGIN IMMEDIATE")

            conn.execute(
                """
                INSERT INTO agent_tasks (
                    task_id,
                    contract_version,
                    parent_task_id,
                    objective,
                    task_category,
                    priority,
                    risk_level,
                    requester,
                    assigned_agent,
                    required_capabilities_json,
                    context_json,
                    constraints_json,
                    provenance_json,
                    execution_context_json,
                    execution_context_sha256,
                    state,
                    created_at,
                    updated_at,
                    legacy_task_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?, ?, ?)
                """,
                (
                    validated.task_id,
                    validated.contract_version,
                    validated.parent_task_id,
                    validated.objective,
                    validated.task_category,
                    validated.priority,
                    validated.risk_level,
                    validated.requester,
                    validated.assigned_agent,
                    self._json(validated.required_capabilities),
                    self._json(validated.context),
                    self._json(validated.constraints),
                    self._json(validated.provenance),
                    validated.state,
                    validated.created_at,
                    validated.updated_at,
                    legacy_task_id,
                ),
            )

            conn.execute(
                """
                INSERT INTO agent_task_events (
                    event_id,
                    task_id,
                    event_type,
                    actor,
                    payload_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    validated.task_id,
                    event_type,
                    actor,
                    self._json(payload),
                    created_at,
                ),
            )

            conn.execute(
                """
                INSERT INTO agent_event_outbox (
                    message_id,
                    event_json,
                    status,
                    attempts,
                    created_at
                )
                VALUES (?, ?, 'PENDING', 0, ?)
                """,
                (
                    message_id,
                    event_json,
                    created_at,
                ),
            )

            conn.commit()

            return {
                "task_id": validated.task_id,
                "event_id": event_id,
                "message_id": message_id,
                "event_type": event_type,
                "state": validated.state,
                "outbox_status": "PENDING",
            }

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    # Lifecycle Policy v1.0
    ALLOWED_TRANSITIONS = {
        "CREATED": {"VALIDATED", "FAILED", "CANCELLED"},
        "VALIDATED": {"AUCTIONED", "FAILED", "CANCELLED"},
        "AUCTIONED": {"ASSIGNED", "BLOCKED", "FAILED", "CANCELLED"},
        "ASSIGNED": {"RUNNING", "BLOCKED", "FAILED", "CANCELLED"},
        "RUNNING": {
            "AWAITING_FOUNDER_APPROVAL",
            "COMPLETED",
            "BLOCKED",
            "FAILED",
            "CANCELLED",
        },
        "AWAITING_FOUNDER_APPROVAL": {"APPROVED", "REJECTED"},
        "APPROVED": {"RUNNING"},
        "BLOCKED": set(),
        "FAILED": set(),
        "CANCELLED": set(),
        "REJECTED": set(),
        "COMPLETED": set(),
    }

    def transition_task(
        self,
        task_id: str,
        *,
        expected_state: str,
        new_state: str,
        actor: str,
        payload: dict | None = None,
    ) -> dict:
        """Atomically change Task state and persist its Event and Outbox."""

        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty UUID string")

        try:
            canonical_task_id = str(uuid.UUID(task_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("task_id must be a valid UUID") from exc

        if not isinstance(expected_state, str) or not expected_state:
            raise ValueError("expected_state must be a non-empty string")

        if not isinstance(new_state, str) or not new_state:
            raise ValueError("new_state must be a non-empty string")

        if not isinstance(actor, str) or not actor.strip():
            raise ValueError("actor must be a non-empty string")

        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object")

        # Validate serializability before opening the transaction.
        details_json = self._json(payload)

        allowed = self.ALLOWED_TRANSITIONS.get(expected_state, set())
        if new_state not in allowed:
            raise TaskRepositoryError(
                f"Transition not allowed: {expected_state} -> {new_state}"
            )

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")

            row = conn.execute(
                """
                SELECT state
                FROM agent_tasks
                WHERE task_id = ?
                """,
                (canonical_task_id,),
            ).fetchone()

            if row is None:
                raise TaskRepositoryError("Task not found")

            current_state = row[0]
            if current_state != expected_state:
                raise TaskRepositoryError(
                    f"Task state conflict: expected {expected_state}, "
                    f"found {current_state}"
                )

            timestamp = conn.execute(
                "SELECT strftime('%Y-%m-%dT%H:%M:%fZ', 'now')"
            ).fetchone()[0]

            updated = conn.execute(
                """
                UPDATE agent_tasks
                SET state = ?, updated_at = ?
                WHERE task_id = ? AND state = ?
                """,
                (
                    new_state,
                    timestamp,
                    canonical_task_id,
                    expected_state,
                ),
            )

            if updated.rowcount != 1:
                raise TaskRepositoryError(
                    "Task state changed during transition"
                )

            event_id = str(uuid.uuid4())
            message_id = event_id
            event_type = "TASK_STATE_TRANSITIONED"

            details = json.loads(details_json)
            event_payload = {
                "from_state": expected_state,
                "to_state": new_state,
                "details": details,
            }

            event = {
                "event_id": event_id,
                "task_id": canonical_task_id,
                "event_type": event_type,
                "actor": actor,
                "payload": event_payload,
                "created_at": timestamp,
            }

            conn.execute(
                """
                INSERT INTO agent_task_events (
                    event_id,
                    task_id,
                    event_type,
                    actor,
                    payload_json,
                    created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    canonical_task_id,
                    event_type,
                    actor,
                    self._json(event_payload),
                    timestamp,
                ),
            )

            conn.execute(
                """
                INSERT INTO agent_event_outbox (
                    message_id,
                    event_json,
                    status,
                    attempts,
                    created_at
                )
                VALUES (?, ?, 'PENDING', 0, ?)
                """,
                (
                    message_id,
                    self._json(event),
                    timestamp,
                ),
            )

            conn.commit()

            return {
                "task_id": canonical_task_id,
                "event_id": event_id,
                "message_id": message_id,
                "event_type": event_type,
                "from_state": expected_state,
                "state": new_state,
                "outbox_status": "PENDING",
            }

        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_task(self, task_id: str) -> TaskContract | None:
        """Load and validate one Task Contract by its exact UUID."""

        if not isinstance(task_id, str) or not task_id.strip():
            raise ValueError("task_id must be a non-empty UUID string")

        try:
            canonical_task_id = str(uuid.UUID(task_id))
        except (ValueError, TypeError, AttributeError) as exc:
            raise ValueError("task_id must be a valid UUID") from exc

        conn = self._connect()

        try:
            row = conn.execute(
                """
                SELECT
                    contract_version,
                    task_id,
                    parent_task_id,
                    objective,
                    task_category,
                    priority,
                    risk_level,
                    requester,
                    assigned_agent,
                    required_capabilities_json,
                    context_json,
                    constraints_json,
                    provenance_json,
                    state,
                    created_at,
                    updated_at
                FROM agent_tasks
                WHERE task_id = ?
                """,
                (canonical_task_id,),
            ).fetchone()

            if row is None:
                return None

            fields = (
                "contract_version",
                "task_id",
                "parent_task_id",
                "objective",
                "task_category",
                "priority",
                "risk_level",
                "requester",
                "assigned_agent",
                "required_capabilities",
                "context",
                "constraints",
                "provenance",
                "state",
                "created_at",
                "updated_at",
            )

            data = dict(zip(fields, row))

            for field, column in (
                ("required_capabilities", "required_capabilities"),
                ("context", "context"),
                ("constraints", "constraints"),
                ("provenance", "provenance"),
            ):
                try:
                    data[field] = json.loads(data[field])
                except (json.JSONDecodeError, TypeError, ValueError) as exc:
                    raise TaskRepositoryError(
                        f"Persisted Task contains invalid JSON: {column}"
                    ) from exc

            try:
                return TaskContract.from_dict(data)
            except ContractValidationError as exc:
                raise TaskRepositoryError(
                    "Persisted Task does not satisfy Task Contract"
                ) from exc

        finally:
            conn.close()

