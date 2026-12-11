"""Concept-specific components. Each one specialises a stage role with its own
configuration, validation, metrics, and errors."""

from qlora_memory_lab.components.approval_gate import adapter as _approval_gate
from qlora_memory_lab.components.audit_recorder import adapter as _audit_recorder
from qlora_memory_lab.components.ranking_cache import adapter as _ranking_cache
from qlora_memory_lab.components.relevance_scorer import adapter as _relevance_scorer
from qlora_memory_lab.components.signal_enricher import adapter as _signal_enricher
from qlora_memory_lab.components.token_budget_governor import adapter as _token_budget_governor

COMPONENT_FACTORIES = {
    "signal_enricher": (_signal_enricher.ROLE, _signal_enricher.build),
    "ranking_cache": (_ranking_cache.ROLE, _ranking_cache.build),
    "token_budget_governor": (_token_budget_governor.ROLE, _token_budget_governor.build),
    "audit_recorder": (_audit_recorder.ROLE, _audit_recorder.build),
    "approval_gate": (_approval_gate.ROLE, _approval_gate.build),
    "relevance_scorer": (_relevance_scorer.ROLE, _relevance_scorer.build),
}
