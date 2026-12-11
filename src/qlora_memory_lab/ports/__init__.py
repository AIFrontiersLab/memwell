"""Ports: the interfaces the application core requires from the outside world.

Adapters under ``qlora_memory_lab.adapters`` implement these protocols. The core never
imports an adapter directly; the composition root (``container.py``) wires them.
"""

from qlora_memory_lab.ports.audit import AuditSink
from qlora_memory_lab.ports.cache import RankingCache
from qlora_memory_lab.ports.corpus import CorpusRepository
from qlora_memory_lab.ports.event_bus import EventBus
from qlora_memory_lab.ports.repository import RunRepository
from qlora_memory_lab.ports.scorer import RelevanceScorer

__all__ = ["AuditSink", "CorpusRepository", "EventBus", "RankingCache", "RelevanceScorer", "RunRepository"]
