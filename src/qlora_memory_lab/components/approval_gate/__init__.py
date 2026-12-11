"""Approval Gate.

Routes runs touching restricted material to a human approver before release.
"""

from qlora_memory_lab.components.approval_gate.adapter import ROLE, build
from qlora_memory_lab.components.approval_gate.config import CONFIG, ApprovalGateConfig
from qlora_memory_lab.components.approval_gate.errors import ApprovalGateError
from qlora_memory_lab.components.approval_gate.service import ApprovalGateService

__all__ = ["CONFIG", "ROLE", "build", "ApprovalGateConfig", "ApprovalGateError", "ApprovalGateService"]
