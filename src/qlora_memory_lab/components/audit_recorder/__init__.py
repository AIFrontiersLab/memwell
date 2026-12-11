"""Audit Recorder.

Writes a hash-chainable audit record for every run, including denials and degradations.
"""

from qlora_memory_lab.components.audit_recorder.adapter import ROLE, build
from qlora_memory_lab.components.audit_recorder.config import CONFIG, AuditRecorderConfig
from qlora_memory_lab.components.audit_recorder.errors import AuditRecorderError
from qlora_memory_lab.components.audit_recorder.service import AuditRecorderService

__all__ = ["CONFIG", "ROLE", "build", "AuditRecorderConfig", "AuditRecorderError", "AuditRecorderService"]
