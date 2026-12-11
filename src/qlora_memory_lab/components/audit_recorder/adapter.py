"""Port and registry adapter for Audit Recorder.

Interface from the architecture specification: ``append(record) -> None``
"""

from __future__ import annotations

from typing import Protocol

from qlora_memory_lab.components.audit_recorder.config import CONFIG
from qlora_memory_lab.components.audit_recorder.service import AuditRecorderService
from qlora_memory_lab.domain.models import PipelineContext

ROLE = CONFIG.role


class AuditRecorderPort(Protocol):
    """Contract the orchestrator relies on."""

    name: str
    role: str

    def process(self, ctx: PipelineContext) -> None: ...

    def describe(self) -> dict: ...


def build(services) -> AuditRecorderService:
    return AuditRecorderService(services)
