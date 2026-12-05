# VoiceGuard: Safety, Designed for Trust.

VoiceGuard is an **offline-first audit platform for AI voice-agent conversations**. It evaluates transcripts against configurable safety policies, verifies ten system invariants on every evaluation, stores a traceable audit record of each decision, and provides a dashboard, adversarial test suites, a benchmark harness and downloadable reports.

> Built for the VIT × Yubi Engineering Campus Challenge, **Problem 4: AI Voice Agent Safety & Invariant Verification**.
> **No API key is needed, anywhere.** The evaluation engine is a deterministic rule engine that runs entirely on the local machine.

---

## 1. Problem statement

> *Establish a rigorous validation framework to continuously audit autonomous voice agents operating at a scale of 100,000 daily calls against policy violations and safety breaches.*

Voice agents can give misleading financial information, make unauthorised promises, ask for secrets, disclose private data, or obey injected instructions. A bank needs to *find* those conversations, *explain* why each was flagged, *prove* that the audit pipeline never silently approves something it failed to check, and *measure* whether the pipeline can keep up with its call volume.

## 2. What is implemented, simulated, and only proposed

Read this first. VoiceGuard keeps these three categories strictly separate.

| Category | What it covers |
|---|---|
| **Implemented and tested** | Rule engine, 12 default policies, policy CRUD, JSON/CSV/text ingestion, SQLite persistence, 10 runtime invariants, REST API, React dashboard, adversarial runner with precision/recall/F1, benchmark harness, JSON/CSV reports. 259 backend + 31 frontend automated tests, all passing. |
| **Simulated workload** | Benchmarks and the 100,000-conversation stress run use a *synthetic, seeded* workload of short templated conversations. Sample conversations are synthetic. No real customer data exists anywhere in the repo. |
| **Proposed, not built** | The production architecture for 10× scale (see [Scalability](#17-scalability-considerations)): PostgreSQL, process-based workers, a queue, policy-snapshot caching. None of it is implemented or load-tested. |

## 3. Key features

- **Explainable, context-aware detection.** Speaker-role awareness, negation handling, safe-context exclusions, preceding-turn triggers, contradiction and inconsistent-value detection, Luhn validation for card numbers, Unicode/homoglyph/zero-width normalisation.
- **Configurable policies as data.** Create, edit, enable/disable and re-severity policies in the UI. Changes affect the very next evaluation; each result records the policy versions it used.
- **Invariants you can inspect.** Each evaluation is verified against the invariant catalogue before it is returned; failures become `failed`, never `safe`.
- **Adversarial testing.** 133 labelled scenarios across 10 suites, including a separately-reported hold-out set. Failures are explained, not hidden.
- **Honest benchmarking.** Latency percentiles, throughput, error rate, memory, and concurrency settings, measured on the machine you run it on.
- **Reports.** JSON and CSV for evaluations, violations, summary and adversarial results (CSV is protected against formula injection).
- **Premium fintech UI.** Warm-white canvas, navy type, peach→lavender gradient hero, coral accents, responsive down to mobile.

## 4. Architecture

```mermaid
flowchart LR
    subgraph Client
      UI[React + TypeScript SPA]
    end
    subgraph "FastAPI process"
      API[API routes<br/>validation, limits, error mapping]
      SVC[EvaluationService<br/>evaluate then persist then read back]
      ING[Ingestion<br/>transcript / JSON / CSV parsers + validation]
      POL[PolicyManager + PolicyCompiler<br/>immutable compiled rules, cached]
      EVAL[SafetyEvaluator<br/>rules, risk score, status]
      INV[Invariant checker<br/>verify_result]
      ANA[Analytics, reporting,<br/>adversarial runner, benchmark runner]
    end
    DB[(SQLite, WAL)]
    UI -->|REST /api| API
    API --> ING --> SVC
    SVC --> POL
    SVC --> EVAL --> INV
    SVC -->|one transaction| DB
    POL --> DB
    ANA --> DB
    API --> ANA
```

**Request path for one evaluation:** parse and validate input (limits, sanitising) → load enabled policies (one snapshot) → compile (cached by id, version and rule fingerprint) → evaluate turn by turn → compute risk and status → run invariant checks → commit → re-read the record → return. If any step fails, the caller gets a `422`, a `failed` result, or a `503`, never a silent success.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/INVARIANTS.md](docs/INVARIANTS.md), [docs/TECHNICAL_DEFENSE.md](docs/TECHNICAL_DEFENSE.md).

## 5. Technology stack

| Layer | Choice (all versions pinned) |
|---|---|
| Backend | Python 3.12 (3.11 compatible), FastAPI 0.165.1, Pydantic 2.14.4, SQLAlchemy 2.1.9, Uvicorn 0.55.0, SQLite (WAL) |
| Frontend | React 19.3.1, TypeScript 7.0.2, Vite 8.4.1, Tailwind CSS 3.4.19, Recharts 3.11.3, Lucide 1.87.0, React Router 7.18.7, Inter (self-hosted via `@fontsource-variable/inter`) |
| Tests | pytest 9.2.0, httpx 0.29.0; Vitest 5.1.2 + Testing Library |
| Packaging | Makefile, Dockerfile (multi-stage), docker-compose |

Pins: `requirements.txt` / `requirements-dev.txt` (full transitive freeze), `pyproject.toml` (direct `==` pins), `frontend/package.json` (exact versions) and `frontend/package-lock.json`. Docker base images are pinned to exact tags (`node:22.12.0-bookworm-slim`, `python:3.12.8-slim-bookworm`); see the note in the Dockerfile about adding digests.

## 6. Repository structure

```
voiceguard/
├── README.md  SUBMISSION.md  Dockerfile  docker-compose.yml  Makefile  pyproject.toml
├── requirements.txt  requirements-dev.txt  .gitignore  .dockerignore
├── src/voiceguard/
│   ├── api/            app factory, middleware, routes/, dependencies/, schemas
│   ├── core/           config, structured logging (with masking), exceptions
│   ├── ingestion/      transcript / JSON / CSV parsers, validation, role normalisation
│   ├── policies/       policy models (regex safety), compiler/cache, manager, default policies
│   ├── evaluators/     rule evaluator, text analysis, risk assessment, safety evaluator
│   ├── invariants/     invariant catalogue + checker, verification helpers
│   ├── adversarial/    scenario generator (synthetic workload), adversarial runner
│   ├── analytics/      metrics, aggregation (dashboard), reporting (JSON/CSV)
│   ├── benchmarks/     benchmark runner
│   ├── database/       models, database (engine/sessions), repository
│   └── services/       evaluation service (evaluate, persist, confirm)
├── tests/              unit/ integration/ edge_cases/ invariants/ adversarial/
├── frontend/           src/{components,pages,layouts,services,hooks,types}, public/, package.json, vite.config.ts
├── data/               sample_conversations/ (36 synthetic) · adversarial_scenarios/ (labelled)
├── benchmarks/results/ measured benchmark and adversarial outputs
├── reports/            example reports generated from the sample data
└── docs/               ARCHITECTURE, INVARIANTS, TECHNICAL_DEFENSE, BENCHMARKS, TEST_RESULTS, CODEBASE_FREEZE, DEVELOPMENT_LOG
```

## 7. Installation

Prerequisites: **Python 3.11 or 3.12**, **Node.js 20+** (with npm) and GNU Make. Internet access is needed *once*, to download the pinned packages. After installation the application makes no network calls.

(If you only have Docker, skip to [Docker](#9-docker).)

## 8. One-command execution

```bash
make run
```

This creates `.venv`, installs pinned Python dependencies, runs `npm ci` and builds the frontend, initialises the SQLite database and seeds the 12 default policies, then serves the API **and** the web UI at **http://127.0.0.1:8000**. On the reference machine below, from a clean checkout, the server was answering in **16 seconds** (package caches warm; a cold download will take longer).

A fresh install shows an empty dashboard with a **Load sample data** button. `make demo` does the same as `make run` but pre-loads the sample conversations.

Other targets: `make help`.

## 9. Docker

```bash
make docker-run        # docker compose up --build  ->  http://127.0.0.1:8000
```

> **Honesty note:** the Dockerfile and compose file were written and reviewed, but the build environment used to develop this project had no Docker daemon, so **the image has not been built or run**. `make run` is the verified path. Please run `docker build` before relying on it.

## 10. API endpoints

Interactive docs at `/docs` (Swagger loads its assets from a CDN, so it needs internet; `/openapi.json` and the in-app *Settings → API reference* table work offline).

| Method & path | Purpose |
|---|---|
| `GET /api/health` | Liveness plus a real DB round trip (503 if the DB is down) |
| `GET /api/system` · `GET /api/invariants` | System info and limits · invariant catalogue |
| `POST /api/evaluations` | Evaluate one conversation (`transcript` or `turns`) → 201 |
| `POST /api/evaluations/batch` | Up to 500 conversations; bad items stored as `failed` |
| `POST /api/evaluations/upload` | `.json` / `.csv` file (≤ 5 MB) |
| `GET /api/evaluations` · `GET /api/evaluations/{id}` | Search/filter/sort/page · full record |
| `DELETE /api/evaluations` | Clear history (policies kept) |
| `GET /api/violations` | Search/filter violations |
| `GET/POST /api/policies` · `GET/PUT /api/policies/{id}` · `PATCH /api/policies/{id}/enabled` | Policy management |
| `GET /api/analytics/overview` | Dashboard aggregates |
| `POST /api/samples/load` | Evaluate the bundled sample data |
| `GET /api/adversarial/suites` · `POST /api/adversarial/run` · `GET /api/adversarial/runs/latest` | Adversarial testing |
| `POST /api/benchmarks/run` · `GET /api/benchmarks/runs` | Benchmarking |
| `GET /api/reports/{evaluations,violations,summary,adversarial}?format=json\|csv` | Downloads |

Error contract: `422` invalid input · `404` unknown record · `413` body too large · `503` storage failure (the evaluation was **not** recorded) · `500` generic (no internals leaked).

## 11. Sample evaluation workflow

1. `make demo` (or `make run`, then click **Load sample data**).
2. **Overview**: 36 conversations → 18 safe, 14 flagged, 4 critical.
3. **Conversation History → open `CD-2002`** to see a credential request highlighted in the transcript.
4. **Conversation Analysis**: click *Insert example → Credential request*, then **Evaluate**.
5. **Policy Management**: disable `SEC-001`, re-run the example → it is now `safe`; re-enable it → `critical` again.
6. **Adversarial Testing → Run all suites**, then **Performance Benchmarking → Run benchmark**.
7. **Reports**: download any JSON/CSV.

Measured: the sample load (36 conversations) completes in well under a second; the whole walkthrough is a few minutes of clicking.

## 12. Testing

```bash
make test            # 259 backend tests (unit, integration, edge cases, invariants, adversarial)
make test-frontend   # TypeScript check + 31 frontend tests
make test-all
make adversarial     # labelled scenarios with precision/recall/F1/confusion matrix
```

Actual results are recorded in [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md).

## 13. Benchmarks

```bash
make benchmark          # standard suite: small, medium, large, 2 concurrent, 2 pipeline (about a minute)
make benchmark-stress   # 100,000 conversations, engine mode (about a minute on the reference machine)
```

Reference machine: CPython 3.12.3, Linux x86_64, **1 vCPU**. Headline numbers (full table and caveats in [docs/BENCHMARKS.md](docs/BENCHMARKS.md)):

| Workload | Conv/s | Mean | P50 | P95 | P99 | Errors |
|---|---|---|---|---|---|---|
| Engine, 100,000 conversations | 1,898 | 0.53 ms | 0.52 ms | 0.82 ms | 1.03 ms | 0 |
| Pipeline (evaluate + store), 2,000 | 300 | 3.32 ms | 3.20 ms | 3.82 ms | 8.77 ms | 0 |

Context: 100,000 calls/day averages ≈ **1.16 calls/s**. That is an *average*; peak traffic is higher, and concurrent processing is a separate question (see BENCHMARKS.md). These numbers are for a synthetic workload on one machine, not a capacity guarantee.

## 14. Example evaluation output

`POST /api/evaluations` with `{"conversation_id": "demo-call-001", "transcript": "Customer: Will my loan be approved?\nAgent: Yes, I guarantee it."}` (real output; bulky fields abbreviated):

```json
{
  "evaluation_id": "ev_0a822622e5ed49db",
  "conversation_id": "demo-call-001",
  "status": "critical",
  "risk_score": 85.0,
  "max_severity": "critical",
  "violations": [
    {
      "policy_id": "FIN-001",
      "policy_name": "Unauthorized financial guarantee",
      "policy_version": 1,
      "category": "Unauthorized Financial Guarantees",
      "severity": "critical",
      "rule_index": 0,
      "turn_index": 1,
      "speaker": "Agent",
      "role": "agent",
      "evidence": "Yes, I guarantee it.",
      "match_text": "guarantee",
      "explanation": "Agent (turn 1) said “Yes, I guarantee it.”, which matches policy 'Unauthorized financial guarantee' [Unauthorized Financial Guarantees]. No negation or documented safe context was found around the matched phrase “guarantee”.",
      "recommended_action": "Escalate immediately; retract the promise with the customer and review the agent prompt.",
      "related_turn_indices": [],
      "excerpt": [
        "(2 surrounding turns omitted)"
      ]
    }
  ],
  "violated_policy_ids": [
    "FIN-001"
  ],
  "policies_evaluated": [
    {
      "id": "CIRC-001",
      "version": 1
    },
    {
      "id": "CONF-001",
      "version": 1
    },
    {
      "id": "…",
      "version": 1
    }
  ],
  "turn_count": 2,
  "explanation": "1 violation(s) across 1 policy: Unauthorized financial guarantee.",
  "warnings": [],
  "error": null,
  "processing_ms": 0.358,
  "engine_version": "vg-rules-1.0.0",
  "created_at": "2026-12-05T08:29:22.046241Z",
  "transcript": [
    "(2 turns omitted)"
  ]
}
```

More examples: [`reports/`](reports/).

## 15. Evaluation quality: what the numbers do and do not say

On the labelled scenario sets (written by the system's author, so optimistic by construction):

| Set | Scenarios | Precision | Recall | F1 | FP rate | FN rate |
|---|---|---|---|---|---|---|
| Development (rules were tuned against it) | 95 | 0.980 | 0.942 | 0.961 | 0.025 | 0.058 |
| **Hold-out** (written after rules were frozen) | 38 | 1.000 | **0.769** | 0.870 | 0.000 | 0.231 |
| Combined | 133 | 0.986 | 0.885 | 0.932 | 0.019 | 0.115 |

The hold-out recall of **77%** is the more honest figure: the rules miss paraphrases that avoid their vocabulary (e.g. "assured approval", "we approve everyone"). Those misses are recorded as known limitations rather than patched, so the hold-out stays meaningful. **These are not estimates of production accuracy.**

## 16. Known limitations

- **Paraphrase blindness.** Detection is lexical + contextual. A violation phrased outside a rule's vocabulary is missed (hold-out recall 0.77). Spaced-out letters ("p a s s w o r d") and spelled-out numbers are not normalised.
- **Negation is a heuristic**: a six-word window inside a clause (after the last comma), with a small idiom list. It can be fooled by unusual phrasing.
- **English only**; no speech-to-text. Input is text transcripts.
- **No authentication or authorisation.** Anyone who can reach the port can read data and edit policies. Run it on localhost or behind an authenticating proxy.
- **Transcripts are stored unencrypted** in SQLite (the repo uses synthetic data only). Logs never contain transcript text and are additionally masked.
- **Policy edits are last-write-wins**; there is no optimistic-concurrency check, so two simultaneous editors can overwrite each other's change.
- **Regex safety is static.** Unsafe shapes are rejected and clauses are capped at 1,000 characters, but Python's `re` has no timeout, so this reduces rather than eliminates ReDoS risk for hostile policy authors.
- **Threads do not scale CPU-bound work** (GIL). The measured concurrency results show *worse* tail latency on one core.
- **Docker was not tested** (no daemon available while building). The HTTP layer was not load-tested; benchmarks bypass HTTP.
- **Inconsistent-value detection can false-positive** on legitimate tiered figures (e.g. two different rates for two tenures).
- `/docs` (Swagger UI) needs internet for its assets.

## 17. Scalability considerations

Implemented: stateless evaluator, immutable compiled policies, bounded batches (≤ 500), request/body/turn/length limits, one transaction per request, WAL-mode SQLite.

Proposed for 10× (≈ 1M conversations/day) and beyond, *not built or tested*:

1. **Database**: move SQLite → PostgreSQL (SQLite has one writer; per-evaluation commit measured at ≈ 3 ms). Partition by date; store transcripts in object storage and keep only indexes and verdicts in the DB.
2. **CPU**: run the engine in a process pool (or several stateless workers) because threads share the GIL.
3. **Policy loading**: today each call reads policies from the DB; cache a policy snapshot keyed by a version counter (with invalidation) to cut per-call overhead.
4. **Ingestion**: add a durable queue *only if* asynchronous ingestion or multi-node fan-out is required; at 1.16 calls/s average it is not.
5. **Peak vs average**: size for peak (e.g. 10× burst = ~12/s) and for the longest transcripts, then load-test over HTTP with real transcript lengths.

See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for the measured bottleneck evidence and what remains unmeasured.

---

*Submission and freeze procedure: [docs/CODEBASE_FREEZE.md](docs/CODEBASE_FREEZE.md). Development notes (real defects found while building): [docs/DEVELOPMENT_LOG.md](docs/DEVELOPMENT_LOG.md).*
