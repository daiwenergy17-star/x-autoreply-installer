"""Strict, versioned Agent Task Contract."""

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Mapping


CONTRACT_VERSION = "1.0"

ALLOWED_STATES = {
    "CREATED",
    "VALIDATED",
    "AUCTIONED",
    "ASSIGNED",
    "RUNNING",
    "AWAITING_FOUNDER_APPROVAL",
    "APPROVED",
    "BLOCKED",
    "FAILED",
    "CANCELLED",
    "REJECTED",
    "COMPLETED",
}

REQUIRED_FIELDS = {
    "contract_version",
    "task_id",
    "objective",
    "task_category",
    "priority",
    "risk_level",
    "requester",
    "required_capabilities",
    "context",
    "constraints",
    "provenance",
    "state",
    "created_at",
    "updated_at",
}

OPTIONAL_FIELDS = {
    "parent_task_id",
    "assigned_agent",
}

ALLOWED_FIELDS = REQUIRED_FIELDS | OPTIONAL_FIELDS


class ContractValidationError(ValueError):
    """Raised when a Task Contract violates its schema."""


def _require_string(
    data: Mapping[str, Any],
    key: str,
    *,
    allow_empty: bool = False,
    max_length: int | None = None,
) -> str:
    value = data.get(key)

    if not isinstance(value, str):
        raise ContractValidationError(f"{key} must be a string")

    if not allow_empty and not value.strip():
        raise ContractValidationError(f"{key} cannot be empty")

    if max_length is not None and len(value) > max_length:
        raise ContractValidationError(
            f"{key} exceeds maximum length {max_length}"
        )

    return value


def _require_integer(
    data: Mapping[str, Any],
    key: str,
    minimum: int,
    maximum: int,
) -> int:
    value = data.get(key)

    # bool is a subclass of int in Python; reject it explicitly.
    if type(value) is not int:
        raise ContractValidationError(f"{key} must be an integer")

    if not minimum <= value <= maximum:
        raise ContractValidationError(
            f"{key} must be between {minimum} and {maximum}"
        )

    return value


def _validate_uuid(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ContractValidationError(f"{field_name} must be a UUID string")

    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        raise ContractValidationError(
            f"{field_name} must be a valid UUID"
        ) from None

    if str(parsed) != value.lower():
        raise ContractValidationError(
            f"{field_name} must use canonical UUID format"
        )

    return str(parsed)


def _validate_timestamp(value: Any, field_name: str) -> str:
    if not isinstance(value, str):
        raise ContractValidationError(
            f"{field_name} must be an ISO-8601 string"
        )

    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ContractValidationError(
            f"{field_name} must be a valid ISO-8601 timestamp"
        ) from None

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ContractValidationError(
            f"{field_name} must include a timezone"
        )

    return value


def _validate_json_object(value: Any, field_name: str) -> dict:
    if not isinstance(value, dict):
        raise ContractValidationError(f"{field_name} must be a JSON object")

    def _has_non_string_keys(
        item: Any,
        seen: set[int] | None = None
    ) -> bool:
        if seen is None:
            seen = set()

        if isinstance(item, (dict, list)):
            identity = id(item)
            if identity in seen:
                return False
            seen.add(identity)

        if isinstance(item, dict):
            for key, child in item.items():
                if not isinstance(key, str):
                    return True
                if _has_non_string_keys(child, seen):
                    return True
        elif isinstance(item, list):
            for child in item:
                if _has_non_string_keys(child, seen):
                    return True

        return False

    if _has_non_string_keys(value):
        raise ContractValidationError(
            f"{field_name} must contain string keys only"
        )

    try:
        json.dumps(value, allow_nan=False)
    except (TypeError, ValueError):
        raise ContractValidationError(
            f"{field_name} must contain valid JSON values"
        ) from None

    return value


def _validate_string_list(value: Any, field_name: str) -> list[str]:
    if not isinstance(value, list):
        raise ContractValidationError(f"{field_name} must be a list")

    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise ContractValidationError(
            f"{field_name} must contain non-empty strings only"
        )

    if len(value) != len(set(value)):
        raise ContractValidationError(
            f"{field_name} cannot contain duplicates"
        )

    return value


@dataclass(frozen=True)
class TaskContract:
    contract_version: str
    task_id: str
    objective: str
    task_category: str
    priority: int
    risk_level: int
    requester: str
    required_capabilities: list[str]
    context: dict
    constraints: dict
    provenance: dict
    state: str
    created_at: str
    updated_at: str
    parent_task_id: str | None = None
    assigned_agent: str | None = None

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "TaskContract":
        if not isinstance(data, Mapping):
            raise ContractValidationError(
                "Contract input must be a mapping"
            )

        unknown = set(data) - ALLOWED_FIELDS
        missing = REQUIRED_FIELDS - set(data)

        if unknown:
            raise ContractValidationError(
                f"Unknown fields: {sorted(unknown)}"
            )

        if missing:
            raise ContractValidationError(
                f"Missing fields: {sorted(missing)}"
            )

        version = _require_string(data, "contract_version")
        if version != CONTRACT_VERSION:
            raise ContractValidationError(
                f"Unsupported contract version: {version}"
            )

        task_id = _validate_uuid(data["task_id"], "task_id")

        parent_task_id = data.get("parent_task_id")
        if parent_task_id is not None:
            parent_task_id = _validate_uuid(
                parent_task_id, "parent_task_id"
            )

        assigned_agent = data.get("assigned_agent")
        if assigned_agent is not None:
            if not isinstance(assigned_agent, str) or not assigned_agent.strip():
                raise ContractValidationError(
                    "assigned_agent must be null or a non-empty string"
                )

        category = _require_string(
            data, "task_category", max_length=128
        )
        state = _require_string(data, "state")

        if state not in ALLOWED_STATES:
            raise ContractValidationError(
                f"Unsupported task state: {state}"
            )

        provenance = _validate_json_object(
            data["provenance"], "provenance"
        )

        _require_string(provenance, "source_type", max_length=128)
        _require_string(provenance, "source_ref", max_length=512)

        created_at = _validate_timestamp(
            data["created_at"], "created_at"
        )
        updated_at = _validate_timestamp(
            data["updated_at"], "updated_at"
        )

        return cls(
            contract_version=version,
            task_id=task_id,
            parent_task_id=parent_task_id,
            objective=_require_string(
                data, "objective", max_length=4096
            ),
            task_category=category,
            priority=_require_integer(data, "priority", 1, 10),
            risk_level=_require_integer(data, "risk_level", 0, 10),
            requester=_require_string(
                data, "requester", max_length=128
            ),
            assigned_agent=assigned_agent,
            required_capabilities=_validate_string_list(
                data["required_capabilities"],
                "required_capabilities",
            ),
            context=_validate_json_object(data["context"], "context"),
            constraints=_validate_json_object(
                data["constraints"], "constraints"
            ),
            provenance=provenance,
            state=state,
            created_at=created_at,
            updated_at=updated_at,
        )

    def to_dict(self) -> dict:
        """Return a JSON-compatible Contract representation."""
        return asdict(self)


def create_task_contract(
    *,
    objective: str,
    task_category: str,
    requester: str,
    risk_level: int,
    priority: int = 5,
    required_capabilities: list[str] | None = None,
    context: dict | None = None,
    constraints: dict | None = None,
    provenance: dict,
    parent_task_id: str | None = None,
) -> TaskContract:
    """Create a new, unassigned Task Contract."""

    now = datetime.now(timezone.utc).isoformat()

    payload = {
        "contract_version": CONTRACT_VERSION,
        "task_id": str(uuid.uuid4()),
        "parent_task_id": parent_task_id,
        "objective": objective,
        "task_category": task_category,
        "priority": priority,
        "risk_level": risk_level,
        "requester": requester,
        "assigned_agent": None,
        "required_capabilities": (
            required_capabilities
            if required_capabilities is not None else []
        ),
        "context": context if context is not None else {},
        "constraints": constraints if constraints is not None else {},
        "provenance": provenance,
        "state": "CREATED",
        "created_at": now,
        "updated_at": now,
    }

    return TaskContract.from_dict(payload)


def validate_agent_assignment(
    *,
    task: TaskContract,
    agent_name: str,
    registry: list,
) -> None:
    """Validate an assigned agent against the existing Agent Registry."""

    matches = [agent for agent in registry if agent.name == agent_name]

    if len(matches) != 1:
        raise ContractValidationError(
            f"Agent must exist exactly once in registry: {agent_name}"
        )

    agent = matches[0]

    if task.task_category not in agent.specialties:
        raise ContractValidationError(
            f"Agent lacks task category capability: {task.task_category}"
        )

    if task.risk_level > agent.max_risk_level:
        raise ContractValidationError(
            f"Agent risk limit exceeded: {task.risk_level} "
            f"> {agent.max_risk_level}"
        )

    missing = set(task.required_capabilities) - set(agent.specialties)
    if missing:
        raise ContractValidationError(
            f"Agent lacks required capabilities: {sorted(missing)}"
        )
