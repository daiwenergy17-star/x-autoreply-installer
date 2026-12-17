from dataclasses import dataclass, field
from typing import Dict

from THOTH_KHEPRI_X.founder.control import SovereignFounderControl

VALID_MODALITIES = {"TEXT", "VOICE", "IMAGE", "VIDEO", "FILE"}


@dataclass
class OmniMessage:
    modality: str
    source: str
    content_ref: str
    mime_type: str = "text/plain"
    metadata: Dict[str, str] = field(default_factory=dict)

    def validate(self) -> None:
        if self.modality not in VALID_MODALITIES:
            raise ValueError(f"Unsupported modality: {self.modality}")
        if not self.content_ref.strip():
            raise ValueError("content_ref cannot be empty")


class McpGatewayContract:
    """MODULE 13 / LAYER 04: Zero-Trust MCP Tool Allowlist & Risk Gate."""

    REGISTERED_TOOLS: Dict[str, int] = {
        "local_memory_search": 1,
        "qx_record_evidence": 2,
        "digital_twin_simulate": 2,
        "os_guarded_action": 2,
        "evolution_deploy": 6,
    }

    def authorize_tool_call(
        self,
        tool_name: str,
        actor: str,
        control: SovereignFounderControl,
        nonce: str = "",
        signature: str = "",
    ) -> str:
        if tool_name not in self.REGISTERED_TOOLS:
            raise PermissionError(f"Unregistered MCP tool blocked: {tool_name}")
        risk = self.REGISTERED_TOOLS[tool_name]
        return control.authorize_action(
            actor=actor,
            action_name=f"MCP:{tool_name}",
            risk_level=risk,
            nonce=nonce,
            signature=signature,
            payload_summary=tool_name,
        )
