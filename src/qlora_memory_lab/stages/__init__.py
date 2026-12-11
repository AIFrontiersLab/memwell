"""Role implementations. Components specialise one of these strategies."""

from qlora_memory_lab.stages.answer import AnswerStage
from qlora_memory_lab.stages.approval import ApprovalStage
from qlora_memory_lab.stages.audit import AuditStage
from qlora_memory_lab.stages.base import Stage, StageServices
from qlora_memory_lab.stages.budget import BudgetStage
from qlora_memory_lab.stages.cache import CacheStage
from qlora_memory_lab.stages.enrich import EnrichStage
from qlora_memory_lab.stages.fallback import FallbackStage
from qlora_memory_lab.stages.ingest import IngestStage
from qlora_memory_lab.stages.policy import PolicyStage
from qlora_memory_lab.stages.retrieve import RetrieveStage
from qlora_memory_lab.stages.score import ScoreStage

ROLE_CLASSES: dict[str, type[Stage]] = {
    "ingest": IngestStage,
    "retrieve": RetrieveStage,
    "enrich": EnrichStage,
    "score": ScoreStage,
    "cache": CacheStage,
    "policy": PolicyStage,
    "budget": BudgetStage,
    "approval": ApprovalStage,
    "fallback": FallbackStage,
    "audit": AuditStage,
    "answer": AnswerStage,
}

__all__ = ["ROLE_CLASSES", "Stage", "StageServices", *[cls.__name__ for cls in ROLE_CLASSES.values()]]
