"""Relevance Scorer.

Scores query-candidate relevance with a deterministic BM25-style reference model.
"""

from qlora_memory_lab.components.relevance_scorer.adapter import ROLE, build
from qlora_memory_lab.components.relevance_scorer.config import CONFIG, RelevanceScorerConfig
from qlora_memory_lab.components.relevance_scorer.errors import RelevanceScorerError
from qlora_memory_lab.components.relevance_scorer.service import RelevanceScorerService

__all__ = ["CONFIG", "ROLE", "build", "RelevanceScorerConfig", "RelevanceScorerError", "RelevanceScorerService"]
