# QLoRA Memory Lab

Optimizing Fine-Tuning with QLoRA: Balancing Quality and Memory Efficiency

[![CI](https://img.shields.io/badge/ci-pytest-blue)](.github/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![Dependencies](https://img.shields.io/badge/runtime%20deps-zero-brightgreen)
![Architecture](https://img.shields.io/badge/architecture-hexagonal-purple)

This repository implements **QLoRA Memory Lab** as **Hexagonal pipeline with pluggable stages**. The concept path centres on **Signal Enricher**, **Ranking Cache**, **Token Budget Governor**, **Audit Recorder**, and **Approval Gate**. In this design, token and spend budgets are enforced before release, high-risk runs pause for human approval, and every decision is recorded for audit. The runtime uses only the Python standard library, so every behaviour in this README can be run and tested on a laptop in seconds.

## Contents

- [Why this exists](#why-this-exists)
- [Architecture at a glance](#architecture-at-a-glance)
- [Pipeline stages](#pipeline-stages)
- [Components](#components)
- [Quick start](#quick-start)
- [HTTP API](#http-api)
- [Configuration](#configuration)
- [Governance model](#governance-model)
- [Resilience model](#resilience-model)
- [Observability](#observability)
- [Design trade-offs](#design-trade-offs)
- [Failure modes](#failure-modes)
- [Project layout](#project-layout)
- [Testing strategy](#testing-strategy)
- [Extending the pipeline](#extending-the-pipeline)
- [Deployment](#deployment)
- [Design integrity](#design-integrity)
- [Limitations](#limitations)

## Why this exists

Large Language Model (LLM) fine-tuning requires significant VRAM, often exceeding consumer hardware limits. The challenge is to optimize the fine-tuning process to balance model quality (accuracy/performance) with memory efficiency, enabling deployment in resource-constrained environments.

QLoRA represents the current state-of-the-art for parameter-efficient fine-tuning. By quantizing the base model to 4-bit precision and updating only low-rank adapters, it achieves a superior balance between memory efficiency and model performance. This architecture democratizes access to LLM customization, allowing developers to fine-tune large models on affordable hardware without significant degradation in output quality.

Most write-ups of Hexagonal pipeline with pluggable stages stop at a box diagram. This repository goes further: every box is a module, every arrow is a port, and every failure mode named in the design has a test that injects it.

## Architecture at a glance

**QLoRA Memory Lab** follows **Hexagonal pipeline with pluggable stages**.

Concept components and how they collaborate:

- **Signal Enricher** (`enrich`): Annotates candidates with token counts and query overlap, and collapses duplicate passages.

- **Ranking Cache** (`cache`): Short-circuits repeated identical requests with a TTL-bounded ranking cache keyed by principal.

- **Token Budget Governor** (`budget`): Enforces per-request and global token ceilings before evidence reaches the answer stage.

- **Audit Recorder** (`audit`): Writes a hash-chainable audit record for every run, including denials and degradations.

- **Approval Gate** (`approval`): Routes runs touching restricted material to a human approver before release.

- **Relevance Scorer** (`score`): Scores query-candidate relevance with a deterministic BM25-style reference model.

The service is hexagonal: inbound adapters (HTTP, CLI) drive an application bus; domain rules and stage strategies sit inside; outbound adapters implement ports for persistence, corpus access, caching, events, and audit. Only `container.py` wires concrete classes.

```mermaid
flowchart TB
    subgraph Inbound[Inbound adapters]
        http[WSGI HTTP API]
        cli[CLI]
    end
    subgraph Application
        bus[Message bus] --> handlers[Use-case handlers]
        handlers --> orch[Orchestrator]
        handlers --> uow[Unit of work]
    end
    subgraph Core[Domain + stages]
        stages[Stage strategies] --> domain[Domain model and rules]
        components[Concept components] --> stages
    end
    subgraph CrossCutting[Cross-cutting]
        res[Resilience]
        gov[Governance]
        obs[Observability]
        wf[Workflows]
    end
    subgraph Outbound[Outbound adapters]
        repo[Run repositories]
        corpus[Corpus]
        cache[TTL cache]
        events[Event bus]
        audit[Audit sinks]
    end
    http --> bus
    cli --> bus
    orch --> stages
    orch --> res
    orch --> obs
    orch --> wf
    stages --> gov
    stages -. ports .-> Outbound
    uow -. ports .-> repo
```

### Request flow

```mermaid
flowchart LR
    client([Client]) --> api[HTTP / CLI adapter]
    api --> bus[[Message bus]]
    bus --> orch{{Orchestrator}}
    orch --> s0["Intake<br/><i>ingest</i>"]
    s0 --> s1["Corpus Retrieval<br/><i>retrieve</i>"]
    s1 --> s2["Signal Enricher<br/><i>enrich</i>"]
    s2 --> s3["Ranking Cache<br/><i>cache</i>"]
    s3 --> s4["Relevance Scorer<br/><i>score</i>"]
    s4 --> s5["Graceful Fallback<br/><i>fallback</i>"]
    s5 --> s6["Access Policy<br/><i>policy</i>"]
    s6 --> s7["Token Budget Governor<br/><i>budget</i>"]
    s7 --> s8["Approval Gate<br/><i>approval</i>"]
    s8 --> s9["Audit Recorder<br/><i>audit</i>"]
    s9 --> s10["Answer Assembly<br/><i>answer</i>"]
    s10 --> out([Outcome: answer or abstain])
    orch -.-> obs[(Metrics / traces / audit)]
    orch -.-> store[(Run repository)]
```

### Data flow

1. Signal Enricher (enrich): Annotates candidates with token counts and query overlap, and collapses duplicate passages.
2. Ranking Cache (cache): Short-circuits repeated identical requests with a TTL-bounded ranking cache keyed by principal.
3. Token Budget Governor (budget): Enforces per-request and global token ceilings before evidence reaches the answer stage.
4. Audit Recorder (audit): Writes a hash-chainable audit record for every run, including denials and degradations.
5. Approval Gate (approval): Routes runs touching restricted material to a human approver before release.
6. Relevance Scorer (score): Scores query-candidate relevance with a deterministic BM25-style reference model.

## Pipeline stages

For **QLoRA Memory Lab**, the default stage order is `intake`, `corpus_retrieval`, `signal_enricher`, `ranking_cache`, `relevance_scorer`, `graceful_fallback`, `access_policy`, `token_budget_governor`, `approval_gate`, `audit_recorder`, and `answer_assembly`. Stages are ordered by role so ingest comes first, policy and budget gates sit before release, and answer assembly is last. Override the topology with `pipeline.stages` in any profile or `QLORA_MEMORY_LAB_PIPELINE__STAGES`.

| # | Stage | Role | Critical | Source |
|---|---|---|---|---|
| 1 | `intake` (Intake) | `ingest` | yes | built-in |
| 2 | `corpus_retrieval` (Corpus Retrieval) | `retrieve` | no | built-in |
| 3 | `signal_enricher` (Signal Enricher) | `enrich` | no | [component](docs/components/signal_enricher.md) |
| 4 | `ranking_cache` (Ranking Cache) | `cache` | no | [component](docs/components/ranking_cache.md) |
| 5 | `relevance_scorer` (Relevance Scorer) | `score` | no | [component](docs/components/relevance_scorer.md) |
| 6 | `graceful_fallback` (Graceful Fallback) | `fallback` | no | built-in |
| 7 | `access_policy` (Access Policy) | `policy` | yes | built-in |
| 8 | `token_budget_governor` (Token Budget Governor) | `budget` | no | [component](docs/components/token_budget_governor.md) |
| 9 | `approval_gate` (Approval Gate) | `approval` | yes | [component](docs/components/approval_gate.md) |
| 10 | `audit_recorder` (Audit Recorder) | `audit` | no | [component](docs/components/audit_recorder.md) |
| 11 | `answer_assembly` (Answer Assembly) | `answer` | yes | built-in |

## Components

| Component | Role | Responsibility |
|---|---|---|
| [Signal Enricher](docs/components/signal_enricher.md) | `enrich` | Annotates candidates with token counts and query overlap, and collapses duplicate passages. |
| [Ranking Cache](docs/components/ranking_cache.md) | `cache` | Short-circuits repeated identical requests with a TTL-bounded ranking cache keyed by principal. |
| [Token Budget Governor](docs/components/token_budget_governor.md) | `budget` | Enforces per-request and global token ceilings before evidence reaches the answer stage. |
| [Audit Recorder](docs/components/audit_recorder.md) | `audit` | Writes a hash-chainable audit record for every run, including denials and degradations. |
| [Approval Gate](docs/components/approval_gate.md) | `approval` | Routes runs touching restricted material to a human approver before release. |
| [Relevance Scorer](docs/components/relevance_scorer.md) | `score` | Scores query-candidate relevance with a deterministic BM25-style reference model. |

Concept modules for **QLoRA Memory Lab** live under `src/qlora_memory_lab/components/` (`signal_enricher/`, `ranking_cache/`, `token_budget_governor/`, `audit_recorder/`, `approval_gate/`, and `relevance_scorer/`). Each folder owns its config, port, service, validators, models, metrics, errors, and registry adapter.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
make test
python -m qlora_memory_lab describe
python -m qlora_memory_lab run examples/requests/governed_query.json
python -m qlora_memory_lab serve --port 8080

# resume a paused high-risk run
# curl -X POST localhost:8080/v1/runs/$RUN_ID/approve -H 'content-type: application/json' \
#   -d '{"principal":{"subject":"admin","roles":["admin"]}}'
```

Library use for **QLoRA Memory Lab**:

```python
from qlora_memory_lab import build_container
from qlora_memory_lab.application.commands import RunPipeline

container = build_container()
outcome = container.bus.handle(RunPipeline(request={
    "query": 'How does QLoRA Memory Lab address: Measure fine-tuning quality and memory trade-offs?',
    "principal": {"subject": "alice", "roles": ["reader"], "groups": ["eng"]},
    "candidates": [{"doc_id": "a", "text": 'Measure fine-tuning quality and memory trade-offs.', "score": 0.8}],
}))
print(outcome["status"], outcome.get("answer"))
```

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/healthz` | Liveness for **QLoRA Memory Lab** |
| GET | `/readyz` | Readiness (stages loaded, breakers closed, hooks healthy) |
| GET | `/metrics` | Prometheus exposition for this service |
| GET | `/v1/pipeline` | Stage topology for `qlora_memory_lab` |
| POST | `/v1/runs` | Execute a run of this pipeline |
| GET | `/v1/runs` | Recent run summaries |
| GET | `/v1/runs/{run_id}` | Full run record including checkpoints |
| POST | `/v1/runs/{run_id}/approve` | Approve a paused high-risk run for **QLoRA Memory Lab** |

A run returns HTTP `200` when completed or abstained, or `202` when it pauses in `awaiting_approval`. Errors share one envelope: `{"error": {"code", "message", "details"}, "request_id"}`. Full reference: [docs/api/http.md](docs/api/http.md) and [docs/api/openapi.yaml](docs/api/openapi.yaml).

## Configuration

Configuration for **QLoRA Memory Lab** follows precedence: code defaults < TOML profile (`--config` or `QLORA_MEMORY_LAB_CONFIG`) < environment (`QLORA_MEMORY_LAB_<SECTION>__<KEY>`). Unknown keys are rejected at startup.

Knobs that matter most for this design: `QLORA_MEMORY_LAB_PIPELINE__TOP_K`, `QLORA_MEMORY_LAB_CACHE__ENABLED`, `QLORA_MEMORY_LAB_BUDGET__DEFAULT_TOKENS`, `QLORA_MEMORY_LAB_GOVERNANCE__APPROVAL_RISK_THRESHOLD`, and `QLORA_MEMORY_LAB_GOVERNANCE__REDACT_PII`.

```bash
QLORA_MEMORY_LAB_PIPELINE__TOP_K=5 QLORA_MEMORY_LAB_CACHE__ENABLED=false python -m qlora_memory_lab config
```

Profiles: [`config/default.toml`](config/default.toml), `development.toml`, `production.toml`, `test.toml`. Reference: [docs/api/configuration.md](docs/api/configuration.md).

## Governance model

Governance for **QLoRA Memory Lab** is centred on **Token Budget Governor**, **Audit Recorder**, and **Approval Gate**, with supporting pipeline controls around the run.

- **Operation authorization:** callers need `run:create` and `run:approve` before they can drive **QLoRA Memory Lab**.
- **Token Budget Governor** (`budget`): Enforces per-request and global token ceilings before evidence reaches the answer stage.
- **Audit Recorder** (`audit`): Writes a hash-chainable audit record for every run, including denials and degradations.
- **Approval Gate** (`approval`): Routes runs touching restricted material to a human approver before release.
- **Fail-closed access policy:** tenant, clearance, and ACL checks deny by default; if the policy stage fails, no candidate survives.
- **PII redaction:** e-mail, phone, SSN, and card numbers are redacted before text reaches answer assembly in **QLoRA Memory Lab**.
- **Evidence-backed release:** answer assembly abstains when surviving evidence is insufficient for **QLoRA Memory Lab**.

Details: [docs/architecture/governance.md](docs/architecture/governance.md), [docs/architecture/security.md](docs/architecture/security.md).

## Resilience model

**QLoRA Memory Lab** treats `intake`, `access_policy`, `approval_gate`, and `answer_assembly` as critical (failure stops or fails closed). Non-critical stages such as `corpus_retrieval`, `signal_enricher`, `ranking_cache`, `relevance_scorer`, and `graceful_fallback` degrade and continue when possible.

| Mechanism | Scope | Behaviour for this service |
|---|---|---|
| Circuit breaker | per stage | closed → open after N failures → half-open after reset |
| Retry | per stage call | exponential backoff, retryable errors only |
| Deadline | per stage | overruns are flagged in events and metrics |
| Bulkhead | per process | rejects work beyond the in-flight limit |
| Rate limiter | per tenant | token bucket on mutating HTTP calls |
| Fallback | pipeline | restores prior-score order when a non-critical stage degrades |

```mermaid
stateDiagram-v2
    [*] --> closed
    closed --> open: failures >= threshold
    open --> half_open: reset timeout elapsed
    half_open --> closed: probe succeeds
    half_open --> open: probe fails
```

Details: [docs/architecture/resilience.md](docs/architecture/resilience.md).

## Observability

Observability is first-class for **QLoRA Memory Lab**:

- Structured JSON logs with run and request ids.
- In-process tracing with nested spans (`run` → `stage:<name>`).
- Prometheus metrics: `pipeline_runs_total`, `stage_executions_total`, `stage_duration_ms`, plus `component_signal_enricher_runs_total`, `component_ranking_cache_runs_total`, `component_token_budget_governor_runs_total`, and `component_audit_recorder_runs_total`.
- Per-stage checkpoints stored with every run record.
- Domain events on an internal bus (`run.started`, `run.completed`, `run.abstained`, `run.failed`, `stage.degraded`, `candidate.denied`, and `approval.requested`).

## Design trade-offs

See [docs/trade-offs.md](docs/trade-offs.md).

The structural decisions are recorded as ADRs in [docs/adr/](docs/adr/).

## Failure modes


Per-stage behaviour in this repository:
| Stage | Role | On failure |
|---|---|---|
| `intake` (Intake) | `ingest` | Run fails; the request never reaches retrieval. |
| `corpus_retrieval` (Corpus Retrieval) | `retrieve` | Run degrades; supplied candidates (if any) continue. |
| `signal_enricher` (Signal Enricher) | `enrich` | Run degrades; candidates continue without annotations. |
| `ranking_cache` (Ranking Cache) | `cache` | Run degrades; the request is treated as a cache miss. |
| `relevance_scorer` (Relevance Scorer) | `score` | Run degrades; fallback restores upstream prior order. |
| `graceful_fallback` (Graceful Fallback) | `fallback` | Run degrades; ordering from the last healthy stage is kept. |
| `access_policy` (Access Policy) | `policy` | Run fails closed: no candidates survive, the run abstains with `policy_unavailable`. |
| `token_budget_governor` (Token Budget Governor) | `budget` | Run degrades; the answer stage still applies `top_k`. |
| `approval_gate` (Approval Gate) | `approval` | Run fails; nothing is released without an approval decision. |
| `audit_recorder` (Audit Recorder) | `audit` | Run degrades; the answer is still returned and the gap is visible in metrics. |
| `answer_assembly` (Answer Assembly) | `answer` | Run fails with `stage_failure:<name>`. |

These behaviours are listed in [docs/failure-modes.md](docs/failure-modes.md) and exercised in `tests/integration/test_degradation.py`.

## Project layout

```text
src/qlora_memory_lab/
├── kernel/          # Result, errors, ids, clock, specification helpers
├── config/          # typed settings, TOML + env loader
├── domain/          # entities, policies, and invariants for QLoRA Memory Lab
├── ports/           # protocols the core needs
├── stages/          # role strategies used by this pipeline
├── components/      # concept components for QLoRA Memory Lab
│   ├── signal_enricher/     # Signal Enricher (enrich)
│   ├── ranking_cache/     # Ranking Cache (cache)
│   ├── token_budget_governor/     # Token Budget Governor (budget)
│   ├── audit_recorder/     # Audit Recorder (audit)
│   ├── approval_gate/     # Approval Gate (approval)
│   ├── relevance_scorer/     # Relevance Scorer (score)
├── application/     # orchestrator, handlers, bus, unit of work
├── resilience/      # breaker, retry, deadline, bulkhead, rate limiter
├── governance/      # policy engine, approvals, budgets, RBAC, redaction
├── observability/   # logging, tracing, metrics, audit, health
├── workflows/       # run state machine and checkpoints
├── plugins/         # stage registry and lifecycle hooks
├── adapters/        # HTTP, CLI, and outbound adapters
├── container.py     # composition root
└── stage_catalog.py # default topology for qlora-memory-lab
tests/               # unit, integration, contract, property, e2e
docs/                # architecture, ADRs, components, runbooks, API
deploy/              # Kubernetes manifests and Helm chart
examples/            # sample requests and corpus for QLoRA Memory Lab
benchmarks/          # throughput and latency harness
```

## Testing strategy

| Layer | Location | What it proves for **QLoRA Memory Lab** |
|---|---|---|
| Unit | `tests/unit/` | each module in isolation with fake clocks and in-memory adapters |
| Component | `tests/unit/components/` | `test_component_signal_enricher.py`, `test_component_ranking_cache.py`, `test_component_token_budget_governor.py`, and `test_component_audit_recorder.py` honour their contracts |
| Contract | `tests/contract/` | adapters satisfy ports; every registered stage honours the stage contract |
| Integration | `tests/integration/` | orchestrator, HTTP, CLI, budget exhaustion, approval flow, degradation, and breaker behaviour |
| Property | `tests/property/` | seeded randomized requests never violate ordering or access invariants |
| Scenario | `tests/e2e/` | data-driven scenarios in `tests/fixtures/scenarios.json` |

```bash
make test
make test-fast
make bench
```

## Extending the pipeline

Register a new stage for **QLoRA Memory Lab** without touching the orchestrator:

```python
from qlora_memory_lab.plugins.registry import StageRegistry
from qlora_memory_lab.stage_catalog import register_all
from qlora_memory_lab.stages.base import Stage

class QloraSignal(Stage):
    role = 'score'
    def process(self, ctx):
        # project-specific enrichment for QLoRA Memory Lab
        for c in ctx.candidates:
            c.score += 0.01
        ctx.candidates.sort(key=lambda c: -c.score)

registry = StageRegistry()
register_all(registry)
registry.register('qlora_signal', 'score', lambda s: QloraSignal('qlora_signal', s), source="plugin")
```

Then add `'qlora_signal'` to `pipeline.stages`. See
[docs/guides/extending-stages.md](docs/guides/extending-stages.md) and
[examples/custom_stage_plugin.py](examples/custom_stage_plugin.py).

## Deployment

- Container image: [`Dockerfile`](Dockerfile) (non-root, health-checked) for `qlora_memory_lab`.
- Local stack: [`docker-compose.yml`](docker-compose.yml).
- Kubernetes: [`deploy/k8s/`](deploy/k8s/) (Deployment, Service, HPA, PDB, NetworkPolicy, ConfigMap).
- Helm: [`deploy/helm/qlora-memory-lab/`](deploy/helm/qlora-memory-lab/).

```mermaid
flowchart LR
    lb[Ingress / load balancer] --> svc[Service]
    svc --> p1[qlora-memory-lab pod 1]
    svc --> p2[qlora-memory-lab pod 2]
    svc --> p3[qlora-memory-lab pod N]
    hpa[HorizontalPodAutoscaler] -. scales .-> p1
    cm[(ConfigMap: TOML profile)] -.-> p1
    prom[(Prometheus)] -. scrapes /metrics .-> svc
    pvc[(Volume: jsonl runs + audit)] -.-> p1
```

## Design integrity

Design decisions for **QLoRA Memory Lab** are recorded as ADRs under [docs/adr/](docs/adr/). The executable test suite in this repository is the authoritative check of runtime behaviour.

## Limitations

- The reference scorer is lexical (BM25-style). Production deployments should register a learned relevance model behind the same `RelevanceScorer` port.
- Persistence is in-memory or JSON Lines. Use a transactional store behind `RunRepository` for multi-replica deployments of **QLoRA Memory Lab**.
- The event bus and tracer are in-process. Bridge them to your platform's messaging and tracing systems via the provided ports.
- Approval tokens use a static development secret by default. Inject a managed secret in production.
- Budget accounting in the reference build is token-oriented; map monetary or tool-call ceilings onto the same budget port for production limits.

## License

MIT. See [LICENSE](LICENSE).
