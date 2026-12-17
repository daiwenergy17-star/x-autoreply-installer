
import unittest
import uuid
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

from THOTH_KHEPRI_X.contracts.task_contract import (
    CONTRACT_VERSION,
    ALLOWED_STATES,
    ContractValidationError,
    TaskContract,
    create_task_contract,
    validate_agent_assignment,
)


def valid_payload():
    now = datetime.now(timezone.utc).isoformat()
    return {
        "contract_version": CONTRACT_VERSION,
        "task_id": str(uuid.uuid4()),
        "objective": "Test objective",
        "task_category": "analysis",
        "priority": 5,
        "risk_level": 3,
        "requester": "founder",
        "required_capabilities": ["analysis", "reasoning"],
        "context": {"source": "unit_test"},
        "constraints": {"read_only": True},
        "provenance": {
            "source_type": "UNIT_TEST",
            "source_ref": "test_task_contract",
        },
        "state": "CREATED",
        "created_at": now,
        "updated_at": now,
        "parent_task_id": None,
        "assigned_agent": None,
    }


class TestTaskContract(unittest.TestCase):

    def test_valid_contract(self):
        task = TaskContract.from_dict(valid_payload())
        self.assertEqual(task.state, "CREATED")
        self.assertEqual(task.contract_version, "1.0")

    def test_to_dict_round_trip(self):
        payload = valid_payload()
        task = TaskContract.from_dict(payload)
        self.assertEqual(task.to_dict(), payload)

    def test_create_task_contract(self):
        task = create_task_contract(
            objective="Analyze system",
            task_category="analysis",
            requester="founder",
            risk_level=2,
            provenance={
                "source_type": "UNIT_TEST",
                "source_ref": "create_test",
            },
        )
        self.assertEqual(task.state, "CREATED")
        self.assertIsNone(task.assigned_agent)
        uuid.UUID(task.task_id)

    def test_generated_task_ids_are_unique(self):
        kwargs = dict(
            objective="Test",
            task_category="analysis",
            requester="founder",
            risk_level=1,
            provenance={
                "source_type": "UNIT_TEST",
                "source_ref": "unique_test",
            },
        )
        first = create_task_contract(**kwargs)
        second = create_task_contract(**kwargs)
        self.assertNotEqual(first.task_id, second.task_id)

    def test_missing_required_field_rejected(self):
        payload = valid_payload()
        del payload["objective"]
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_unknown_field_rejected(self):
        payload = valid_payload()
        payload["unexpected"] = True
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_wrong_contract_version_rejected(self):
        payload = valid_payload()
        payload["contract_version"] = "2.0"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_invalid_task_uuid_rejected(self):
        payload = valid_payload()
        payload["task_id"] = "not-a-uuid"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_uppercase_task_uuid_normalized(self):
        payload = valid_payload()
        original_uuid = str(uuid.uuid4())
        payload["task_id"] = original_uuid.upper()
        task = TaskContract.from_dict(payload)
        self.assertEqual(task.task_id, original_uuid)

    def test_invalid_parent_uuid_rejected(self):
        payload = valid_payload()
        payload["parent_task_id"] = "invalid"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_invalid_state_rejected(self):
        payload = valid_payload()
        payload["state"] = "UNKNOWN"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_all_allowed_states_accepted(self):
        for state in ALLOWED_STATES:
            with self.subTest(state=state):
                payload = valid_payload()
                payload["state"] = state
                TaskContract.from_dict(payload)

    def test_priority_out_of_range_rejected(self):
        for priority in (0, 11):
            with self.subTest(priority=priority):
                payload = valid_payload()
                payload["priority"] = priority
                with self.assertRaises(ContractValidationError):
                    TaskContract.from_dict(payload)

    def test_boolean_priority_rejected(self):
        payload = valid_payload()
        payload["priority"] = True
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_risk_out_of_range_rejected(self):
        for risk in (-1, 11):
            with self.subTest(risk=risk):
                payload = valid_payload()
                payload["risk_level"] = risk
                with self.assertRaises(ContractValidationError):
                    TaskContract.from_dict(payload)

    def test_naive_timestamp_rejected(self):
        payload = valid_payload()
        payload["created_at"] = "2026-01-01T12:00:00"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_invalid_timestamp_rejected(self):
        payload = valid_payload()
        payload["updated_at"] = "not-a-timestamp"
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_invalid_json_nan_rejected(self):
        payload = valid_payload()
        payload["context"] = {"value": float("nan")}
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_duplicate_capabilities_rejected(self):
        payload = valid_payload()
        payload["required_capabilities"] = ["analysis", "analysis"]
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_invalid_provenance_rejected(self):
        payload = valid_payload()
        payload["provenance"] = {"source_type": "UNIT_TEST"}
        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_integer_json_key_rejected(self):
        payload = valid_payload()
        payload["context"] = {1: "value"}

        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

    def test_nested_integer_json_key_rejected(self):
        payload = valid_payload()
        payload["context"] = {
            "metadata": {
                1: "value"
            }
        }

        with self.assertRaises(ContractValidationError):
            TaskContract.from_dict(payload)

class TestAgentAssignment(unittest.TestCase):

    def setUp(self):
        self.task = TaskContract.from_dict(valid_payload())
        self.agent = SimpleNamespace(
            name="Analyst",
            specialties=["analysis", "reasoning"],
            max_risk_level=5,
        )

    def test_valid_assignment(self):
        validate_agent_assignment(
            task=self.task,
            agent_name="Analyst",
            registry=[self.agent],
        )

    def test_missing_agent_rejected(self):
        with self.assertRaises(ContractValidationError):
            validate_agent_assignment(
                task=self.task,
                agent_name="Missing",
                registry=[self.agent],
            )

    def test_duplicate_agent_rejected(self):
        with self.assertRaises(ContractValidationError):
            validate_agent_assignment(
                task=self.task,
                agent_name="Analyst",
                registry=[self.agent, self.agent],
            )

    def test_category_mismatch_rejected(self):
        agent = SimpleNamespace(
            name="Analyst",
            specialties=["reasoning"],
            max_risk_level=5,
        )
        with self.assertRaises(ContractValidationError):
            validate_agent_assignment(
                task=self.task,
                agent_name="Analyst",
                registry=[agent],
            )

    def test_risk_limit_exceeded(self):
        agent = SimpleNamespace(
            name="Analyst",
            specialties=["analysis", "reasoning"],
            max_risk_level=2,
        )
        with self.assertRaises(ContractValidationError):
            validate_agent_assignment(
                task=self.task,
                agent_name="Analyst",
                registry=[agent],
            )

    def test_missing_capability_rejected(self):
        agent = SimpleNamespace(
            name="Analyst",
            specialties=["analysis"],
            max_risk_level=5,
        )
        with self.assertRaises(ContractValidationError):
            validate_agent_assignment(
                task=self.task,
                agent_name="Analyst",
                registry=[agent],
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)

