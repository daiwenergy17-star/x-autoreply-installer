import json
import os
import sqlite3
import tempfile
import unittest
import uuid

from THOTH_KHEPRI_X.contracts.task_contract import (
    create_task_contract,
)
from THOTH_KHEPRI_X.governance.audit import init_db
from THOTH_KHEPRI_X.migrations.ws021_schema import (
    migrate_ws021_schema,
)
from THOTH_KHEPRI_X.persistence.task_repository import (
    TaskRepository,
    TaskRepositoryError,
)


class TestTaskRepository(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(
            self.tmpdir.name,
            "repository_test.db",
        )

        init_db(self.db_path)
        migration = migrate_ws021_schema(self.db_path)

        self.assertEqual(migration["status"], "APPLIED")

        self.repository = TaskRepository(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def make_task(self, **kwargs):
        defaults = {
            "objective": "Repository integration test",
            "task_category": "analysis",
            "requester": "founder",
            "risk_level": 2,
            "provenance": {
                "source_type": "UNIT_TEST",
                "source_ref": "test_task_repository",
            },
            "context": {
                "nested": {
                    "source": "temporary_database",
                },
            },
        }
        defaults.update(kwargs)
        return create_task_contract(**defaults)

    def counts(self):
        conn = sqlite3.connect(self.db_path)
        try:
            return {
                table: conn.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]
                for table in (
                    "agent_tasks",
                    "agent_task_events",
                    "agent_event_outbox",
                )
            }
        finally:
            conn.close()

    def test_create_task_persists_all_three_records(self):
        task = self.make_task()

        result = self.repository.create_task(task)

        self.assertEqual(result["task_id"], task.task_id)
        self.assertEqual(result["event_type"], "TASK_CREATED")
        self.assertEqual(result["state"], "CREATED")
        self.assertEqual(result["outbox_status"], "PENDING")
        self.assertEqual(result["event_id"], result["message_id"])

        self.assertEqual(
            self.counts(),
            {
                "agent_tasks": 1,
                "agent_task_events": 1,
                "agent_event_outbox": 1,
            },
        )

    def test_event_and_outbox_reference_same_task_and_event(self):
        task = self.make_task()
        result = self.repository.create_task(task)

        conn = sqlite3.connect(self.db_path)
        try:
            event = conn.execute(
                """
                SELECT event_id, task_id, event_type, actor, payload_json
                FROM agent_task_events
                """
            ).fetchone()

            outbox = conn.execute(
                """
                SELECT message_id, event_json, status, attempts
                FROM agent_event_outbox
                """
            ).fetchone()

            envelope = json.loads(outbox[1])

            self.assertEqual(event[0], result["event_id"])
            self.assertEqual(event[1], task.task_id)
            self.assertEqual(event[2], "TASK_CREATED")
            self.assertEqual(event[3], task.requester)

            self.assertEqual(outbox[0], result["message_id"])
            self.assertEqual(outbox[2], "PENDING")
            self.assertEqual(outbox[3], 0)

            self.assertEqual(envelope["event_id"], event[0])
            self.assertEqual(envelope["task_id"], event[1])
            self.assertEqual(envelope["event_type"], event[2])
        finally:
            conn.close()

    def test_valid_legacy_task_id_is_linked(self):
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                """
                INSERT INTO task_queue (agent_name, task_payload, status)
                VALUES (?, ?, ?)
                """,
                ("legacy-agent", "legacy payload", "PENDING"),
            )
            legacy_id = cursor.lastrowid
            conn.commit()
        finally:
            conn.close()

        task = self.make_task()
        self.repository.create_task(
            task,
            legacy_task_id=legacy_id,
        )

        conn = sqlite3.connect(self.db_path)
        try:
            row = conn.execute(
                "SELECT legacy_task_id FROM agent_tasks WHERE task_id=?",
                (task.task_id,),
            ).fetchone()
            legacy = conn.execute(
                "SELECT status FROM task_queue WHERE task_id=?",
                (legacy_id,),
            ).fetchone()

            self.assertEqual(row[0], legacy_id)
            self.assertEqual(legacy[0], "PENDING")
        finally:
            conn.close()

    def test_invalid_legacy_id_rolls_back_everything(self):
        task = self.make_task()

        with self.assertRaises(sqlite3.IntegrityError):
            self.repository.create_task(
                task,
                legacy_task_id=999999,
            )

        self.assertEqual(
            self.counts(),
            {
                "agent_tasks": 0,
                "agent_task_events": 0,
                "agent_event_outbox": 0,
            },
        )

    def test_duplicate_task_id_rolls_back_second_attempt(self):
        task = self.make_task()
        self.repository.create_task(task)

        with self.assertRaises(sqlite3.IntegrityError):
            self.repository.create_task(task)

        self.assertEqual(
            self.counts(),
            {
                "agent_tasks": 1,
                "agent_task_events": 1,
                "agent_event_outbox": 1,
            },
        )

    def test_missing_parent_rolls_back_everything(self):
        task = self.make_task(
            parent_task_id=str(uuid.uuid4()),
        )

        with self.assertRaises(sqlite3.IntegrityError):
            self.repository.create_task(task)

        self.assertEqual(
            self.counts(),
            {
                "agent_tasks": 0,
                "agent_task_events": 0,
                "agent_event_outbox": 0,
            },
        )

    def test_missing_database_is_not_created(self):
        missing = os.path.join(
            self.tmpdir.name,
            "must_not_be_created.db",
        )

        with self.assertRaises(FileNotFoundError):
            TaskRepository(missing)

        self.assertFalse(os.path.exists(missing))

    def test_invalid_legacy_id_type_is_rejected(self):
        task = self.make_task()

        with self.assertRaises(ValueError):
            self.repository.create_task(
                task,
                legacy_task_id=True,
            )

        self.assertEqual(
            self.counts(),
            {
                "agent_tasks": 0,
                "agent_task_events": 0,
                "agent_event_outbox": 0,
            },
        )



    def test_missing_migration_is_rejected(self):
        un_migrated_db = os.path.join(
            self.tmpdir.name,
            "un_migrated.db",
        )
        init_db(un_migrated_db)

        repository = TaskRepository(un_migrated_db)
        task = self.make_task()

        with self.assertRaises(TaskRepositoryError):
            repository.create_task(task)

        conn = sqlite3.connect(un_migrated_db)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            self.assertNotIn("agent_tasks", tables)
        finally:
            conn.close()

    def test_wrong_migration_version_is_rejected(self):
        wrong_version_db = os.path.join(
            self.tmpdir.name,
            "wrong_version.db",
        )
        init_db(wrong_version_db)

        conn = sqlite3.connect(wrong_version_db)
        try:
            conn.execute(
                """
                CREATE TABLE schema_migrations (
                    version TEXT PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                INSERT INTO schema_migrations(version, applied_at)
                VALUES (?, ?)
                """,
                ("WS-99.0", "test"),
            )
            conn.commit()
        finally:
            conn.close()

        repository = TaskRepository(wrong_version_db)
        task = self.make_task()

        with self.assertRaises(TaskRepositoryError):
            repository.create_task(task)

        conn = sqlite3.connect(wrong_version_db)
        try:
            self.assertEqual(
                conn.execute(
                    "SELECT version FROM schema_migrations"
                ).fetchall(),
                [("WS-99.0",)],
            )
        finally:
            conn.close()



    def test_get_task_round_trip_preserves_contract_fields(self):
        from dataclasses import replace

        parent = self.make_task(objective="Parent task")
        self.repository.create_task(parent)

        child = self.make_task(
            objective="Child task",
            parent_task_id=parent.task_id,
            priority=8,
            required_capabilities=["analysis", "verification"],
            context={
                "nested": {
                    "items": [1, "two", {"enabled": True}],
                },
            },
            constraints={
                "limits": {
                    "max_attempts": 3,
                    "allow_external": False,
                },
            },
            provenance={
                "source_type": "UNIT_TEST",
                "source_ref": "round_trip",
                "metadata": {"origin": "test"},
            },
        )
        child = replace(child, assigned_agent="agent-test")

        self.repository.create_task(child)

        loaded = self.repository.get_task(child.task_id)

        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.to_dict(), child.to_dict())

    def test_get_task_returns_none_when_task_does_not_exist(self):
        result = self.repository.get_task(str(uuid.uuid4()))
        self.assertIsNone(result)

    def test_get_task_rejects_invalid_uuid(self):
        with self.assertRaises(ValueError):
            self.repository.get_task("not-a-valid-uuid")

    def test_get_task_rejects_corrupted_persisted_json(self):
        task = self.make_task()
        self.repository.create_task(task)

        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "UPDATE agent_tasks SET context_json = ? WHERE task_id = ?",
                ("{invalid-json", task.task_id),
            )
            conn.commit()
        finally:
            conn.close()

        with self.assertRaises(TaskRepositoryError):
            self.repository.get_task(task.task_id)



    def test_valid_transition_persists_state_event_and_outbox(self):
        task = self.make_task()
        self.repository.create_task(task)

        result = self.repository.transition_task(
            task.task_id,
            expected_state="CREATED",
            new_state="VALIDATED",
            actor="founder",
            payload={"reason": "contract checks passed"},
        )

        self.assertEqual(result["state"], "VALIDATED")
        self.assertEqual(result["from_state"], "CREATED")
        self.assertEqual(result["event_id"], result["message_id"])

        loaded = self.repository.get_task(task.task_id)
        self.assertEqual(loaded.state, "VALIDATED")

        conn = sqlite3.connect(self.db_path)
        try:
            event = conn.execute(
                """
                SELECT event_id, task_id, event_type, actor, payload_json
                FROM agent_task_events
                WHERE event_id = ?
                """,
                (result["event_id"],),
            ).fetchone()

            outbox = conn.execute(
                """
                SELECT message_id, event_json, status, attempts
                FROM agent_event_outbox
                WHERE message_id = ?
                """,
                (result["message_id"],),
            ).fetchone()

            self.assertEqual(event[1], task.task_id)
            self.assertEqual(event[2], "TASK_STATE_TRANSITIONED")
            self.assertEqual(event[3], "founder")

            event_payload = json.loads(event[4])
            self.assertEqual(event_payload["from_state"], "CREATED")
            self.assertEqual(event_payload["to_state"], "VALIDATED")

            envelope = json.loads(outbox[1])
            self.assertEqual(envelope["event_id"], event[0])
            self.assertEqual(envelope["task_id"], task.task_id)
            self.assertEqual(outbox[0], event[0])
            self.assertEqual(outbox[2], "PENDING")
            self.assertEqual(outbox[3], 0)
        finally:
            conn.close()

    def test_invalid_transition_is_rejected_without_changes(self):
        task = self.make_task()
        self.repository.create_task(task)
        before = self.counts()

        with self.assertRaises(TaskRepositoryError):
            self.repository.transition_task(
                task.task_id,
                expected_state="CREATED",
                new_state="RUNNING",
                actor="founder",
            )

        self.assertEqual(self.counts(), before)
        self.assertEqual(
            self.repository.get_task(task.task_id).state,
            "CREATED",
        )

    def test_expected_state_conflict_is_rejected(self):
        task = self.make_task()
        self.repository.create_task(task)
        before = self.counts()

        with self.assertRaises(TaskRepositoryError):
            self.repository.transition_task(
                task.task_id,
                expected_state="VALIDATED",
                new_state="AUCTIONED",
                actor="founder",
            )

        self.assertEqual(self.counts(), before)
        self.assertEqual(
            self.repository.get_task(task.task_id).state,
            "CREATED",
        )

    def test_missing_task_transition_is_rejected(self):
        before = self.counts()

        with self.assertRaises(TaskRepositoryError):
            self.repository.transition_task(
                str(uuid.uuid4()),
                expected_state="CREATED",
                new_state="VALIDATED",
                actor="founder",
            )

        self.assertEqual(self.counts(), before)

    def test_outbox_failure_rolls_back_state_and_event(self):
        task = self.make_task()
        self.repository.create_task(task)
        before = self.counts()

        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                CREATE TRIGGER reject_test_outbox
                BEFORE INSERT ON agent_event_outbox
                BEGIN
                    SELECT RAISE(ABORT, 'forced outbox failure');
                END
                """
            )
            conn.commit()
        finally:
            conn.close()

        with self.assertRaises(sqlite3.IntegrityError):
            self.repository.transition_task(
                task.task_id,
                expected_state="CREATED",
                new_state="VALIDATED",
                actor="founder",
            )

        self.assertEqual(self.counts(), before)
        self.assertEqual(
            self.repository.get_task(task.task_id).state,
            "CREATED",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
