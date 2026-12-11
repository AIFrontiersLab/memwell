"""Composition root: the only module that knows every concrete adapter.

``build_container`` turns ``Settings`` into a fully wired object graph. Tests and
embedders pass their own clock, corpus, or scorer to swap behaviour without
monkeypatching.
"""

from __future__ import annotations

from dataclasses import dataclass

from qlora_memory_lab.adapters.outbound.audit_sink import InMemoryAuditSink
from qlora_memory_lab.adapters.outbound.event_bus import InMemoryEventBus
from qlora_memory_lab.adapters.outbound.jsonl_repository import JsonlRunRepository
from qlora_memory_lab.adapters.outbound.lexical_scorer import LexicalScorer
from qlora_memory_lab.adapters.outbound.memory_corpus import InMemoryCorpus
from qlora_memory_lab.adapters.outbound.memory_repository import InMemoryRunRepository
from qlora_memory_lab.adapters.outbound.ttl_cache import TTLRankingCache
from qlora_memory_lab.application.bus import MessageBus
from qlora_memory_lab.application.commands import ApproveRun, RunPipeline
from qlora_memory_lab.application.handlers import (
    ApproveRunHandler,
    DescribePipelineHandler,
    GetRunHandler,
    ListRunsHandler,
    RunPipelineHandler,
)
from qlora_memory_lab.application.orchestrator import Orchestrator
from qlora_memory_lab.application.queries import DescribePipeline, GetRun, ListRuns
from qlora_memory_lab.application.unit_of_work import UnitOfWork
from qlora_memory_lab.config.settings import Settings
from qlora_memory_lab.governance.approvals import ApprovalService
from qlora_memory_lab.governance.budgets import BudgetGuard
from qlora_memory_lab.governance.policy_engine import PolicyEngine
from qlora_memory_lab.governance.redaction import Redactor
from qlora_memory_lab.kernel.clock import Clock, SystemClock
from qlora_memory_lab.observability.health import HealthRegistry
from qlora_memory_lab.observability.logging import configure as configure_logging
from qlora_memory_lab.observability.metrics import MetricsRegistry
from qlora_memory_lab.observability.tracing import Tracer
from qlora_memory_lab.plugins.hooks import HookManager
from qlora_memory_lab.plugins.registry import StageRegistry
from qlora_memory_lab.resilience.bulkhead import Bulkhead
from qlora_memory_lab.resilience.circuit_breaker import BreakerState, CircuitBreaker
from qlora_memory_lab.resilience.rate_limiter import KeyedRateLimiter
from qlora_memory_lab.resilience.retry import RetryPolicy
from qlora_memory_lab.stage_catalog import register_all
from qlora_memory_lab.stages.base import StageServices
from qlora_memory_lab.workflows.checkpoint import CheckpointStore


@dataclass
class Container:
    settings: Settings
    clock: Clock
    services: StageServices
    registry: StageRegistry
    stages: list
    orchestrator: Orchestrator
    runs: object
    bus: MessageBus
    health: HealthRegistry
    metrics: MetricsRegistry
    tracer: Tracer
    event_bus: InMemoryEventBus
    hooks: HookManager
    breakers: dict
    rate_limiter: KeyedRateLimiter
    checkpoints: CheckpointStore


def build_container(
    settings: Settings | None = None,
    *,
    clock: Clock | None = None,
    corpus=None,
    scorer=None,
    registry: StageRegistry | None = None,
) -> Container:
    settings = settings or Settings()
    clock = clock or SystemClock()
    configure_logging(settings.app.log_level)

    metrics = MetricsRegistry()
    tracer = Tracer(clock)
    event_bus = InMemoryEventBus()
    hooks = HookManager()
    checkpoints = CheckpointStore()
    cache = TTLRankingCache(settings.cache.capacity, settings.cache.ttl_seconds, clock=clock) if settings.cache.enabled else None

    gov = settings.governance
    services = StageServices(
        settings=settings,
        clock=clock,
        scorer=scorer or LexicalScorer(),
        corpus=corpus if corpus is not None else InMemoryCorpus(),
        cache=cache,
        audit=InMemoryAuditSink(),
        metrics=metrics,
        policy_engine=PolicyEngine(gov.role_clearances, gov.default_clearance),
        redactor=Redactor(),
        approvals=ApprovalService(),
        budget_guard=BudgetGuard(settings.budget.default_tokens, settings.budget.hard_limit_tokens),
    )

    if registry is None:
        registry = StageRegistry()
        register_all(registry)
    stages = registry.build(settings.pipeline.stages, services)

    res = settings.resilience
    breakers = {
        s.name: CircuitBreaker(s.name, failure_threshold=res.breaker_failure_threshold, reset_seconds=res.breaker_reset_seconds, clock=clock)
        for s in stages
    }
    orchestrator = Orchestrator(
        stages,
        clock=clock,
        tracer=tracer,
        metrics=metrics,
        event_bus=event_bus,
        hooks=hooks,
        checkpoints=checkpoints,
        cache=cache,
        breakers=breakers,
        retry=RetryPolicy(attempts=res.retry_attempts, base_delay=res.retry_base_delay, clock=clock),
        bulkhead=Bulkhead("pipeline", res.bulkhead_limit),
        stage_timeout_ms=settings.pipeline.stage_timeout_ms,
    )

    runs = JsonlRunRepository(settings.storage.path) if settings.storage.backend == "jsonl" else InMemoryRunRepository()
    run_handler = RunPipelineHandler(orchestrator, UnitOfWork(runs), checkpoints, clock)
    bus = MessageBus()
    bus.register(RunPipeline, run_handler)
    bus.register(ApproveRun, ApproveRunHandler(services.approvals, UnitOfWork(runs), run_handler))
    bus.register(GetRun, GetRunHandler(runs))
    bus.register(ListRuns, ListRunsHandler(runs))
    bus.register(DescribePipeline, DescribePipelineHandler(stages, registry))

    health = HealthRegistry()
    health.register("stages_loaded", lambda: len(stages) > 0)
    health.register("breakers_closed", lambda: all(b.state is not BreakerState.OPEN for b in breakers.values()))
    health.register("hooks_healthy", lambda: len(hooks.failures) == 0)

    return Container(
        settings=settings,
        clock=clock,
        services=services,
        registry=registry,
        stages=stages,
        orchestrator=orchestrator,
        runs=runs,
        bus=bus,
        health=health,
        metrics=metrics,
        tracer=tracer,
        event_bus=event_bus,
        hooks=hooks,
        breakers=breakers,
        rate_limiter=KeyedRateLimiter(res.rate_limit_per_second, res.rate_limit_burst, clock=clock),
        checkpoints=checkpoints,
    )
