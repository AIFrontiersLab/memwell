"""Port and registry adapter for Token Budget Governor.

Interface from the architecture specification: ``for_request(request) -> TokenBudget``
"""

from __future__ import annotations

from typing import Protocol

from qlora_memory_lab.components.token_budget_governor.config import CONFIG
from qlora_memory_lab.components.token_budget_governor.service import TokenBudgetGovernorService
from qlora_memory_lab.domain.models import PipelineContext

ROLE = CONFIG.role


class TokenBudgetGovernorPort(Protocol):
    """Contract the orchestrator relies on."""

    name: str
    role: str

    def process(self, ctx: PipelineContext) -> None: ...

    def describe(self) -> dict: ...


def build(services) -> TokenBudgetGovernorService:
    return TokenBudgetGovernorService(services)
