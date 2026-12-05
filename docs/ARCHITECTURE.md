# Architecture

## Layers and responsibilities

| Package | Responsibility | Depends on |
|---|---|---|
| `api/` | HTTP only: routing, request/response schemas, error mapping, middleware (body-size limit, security headers). No business logic. | services, analytics, repository |
| `services/evaluation_service.py` | The evaluate → persist → read-back workflow. Enforces I3, I9, I10. | evaluators, database, policies |
| `ingestion/` | Parse transcript/JSON/CSV into `Conversation`; validate limits; sanitise control characters; normalise speaker roles. | core |
| `policies/` | Policy and rule models (with regex safety checks), compiler with a bounded thread-safe cache, manager (CRUD, versioning, seeding), default policies. | core, database |
| `evaluators/` | `text_analysis` (normalisation, clauses, negation, Luhn), `rule_evaluator` (the detection algorithm), `risk_assessment` (score formula), `safety_evaluator` (orchestration + failure handling). Pure functions of their inputs. | policies, invariants |
| `invariants/` | Invariant catalogue, `check_result`, `verify_result`, fingerprinting, batch identity check. | evaluators.models |
| `database/` | SQLAlchemy models, engine/session management (WAL, FK on, schema version), repository functions. | — |
| `analytics/` | Dashboard aggregation, JSON/CSV reports, metrics maths. | database |
| `adversarial/` | Synthetic workload generator; labelled-scenario runner computing confusion matrices. | evaluators, ingestion |
| `benchmarks/` | Repeatable benchmark harness (engine and pipeline modes). | adversarial (workload), services |
| `core/` | Settings (env-driven, immutable), structured JSON logging with masking, exceptions. | — |

Dependencies point downward only; `evaluators` never import `api` or `database`.

## Evaluation algorithm (per conversation)

1. **Normalise** each turn: NFKC, strip zero-width characters, fold common Cyrillic/Greek look-alikes, collapse whitespace.
2. **Effective role**: `agent`, `customer`, `system`; unrecognised labels are evaluated as `agent` (fail towards detection) and a warning is attached.
3. For each active policy and each rule whose `speakers` include the turn's role:
   - **Pre-filter** the whole turn with one combined regex (cheap rejection of most turns).
   - **Trigger check** (optional): a prior turn by a *different* speaker, within `trigger_window`, must match a trigger pattern (e.g. an injection attempt).
   - **Clause split** at sentence ends, dashes and contrastive conjunctions (but/however/although…).
   - For each clause, find the first match that is **not negated** (cue within six words before the match, same clause, after the last comma, minus idioms such as "don't hesitate"), **not excluded** (safe-context patterns before/at the match) and **passes the validator** (Luhn for card numbers).
   - **Context check** (optional): a topical pattern in the same turn or in the previous `context_window` turns.
4. Other rule modes: **contradiction** (claim A and claim B in *different* agent turns) and **inconsistent values** (two different captured values for the same quantity).
5. De-duplicate evidence within a policy, cap at 25 violations per policy, sort deterministically.
6. **Risk score** and status from the severities (`evaluators/risk_assessment.py`): `r_p = min(0.99, w·(1 + 0.1·min(n_p−1, 4)))`, `score = 100·(1 − Π(1 − r_p))`, with weights low .10 / medium .25 / high .50 / critical .85. Ordinal prioritisation score, **not** a probability. Status derives from the *maximum severity*, not the score.
7. **Verify invariants**; any exception → `failed`.

## Database schema (SQLite, WAL, foreign keys on)

| Table | Columns (key ones) | Notes |
|---|---|---|
| `schema_meta` | key, value | Records `schema_version`; start-up refuses a mismatched version |
| `policies` | id PK, name, category, severity, enabled, builtin, version, rules_json, updated_at | Rules stored as JSON; version increments on every change |
| `evaluations` | id PK, conversation_id (idx), status (idx), risk_score, max_severity (idx), violation_count, turn_count, processing_ms, engine_version, error, created_at (idx), result_json | `result_json` is the full audit record including the transcript; composite index (created_at, status) |
| `violations` | id PK, evaluation_id FK ON DELETE CASCADE (idx), conversation_id, policy_id (idx), category (idx), severity (idx), turn_index, speaker, evidence, explanation, recommended_action, created_at | Denormalised for fast filtering and reports |
| `runs` | id PK, kind (`adversarial`/`benchmark`), created_at, payload_json | Stored run results shown in the UI |

Initialisation is idempotent (`create_all` + a schema-version row); there is no migration framework. A schema change today requires deleting `var/voiceguard.db` (the start-up error says so). That is a deliberate scope decision, listed under limitations.

Order-of-magnitude storage: the 36 sample conversations (3–5 turns each) average ≈ 1.7 KB of `result_json`. Real transcripts will be larger; at-scale storage has not been measured.

## Concurrency model

- Route handlers are plain `def`, so FastAPI runs them in its thread pool; the event loop is never blocked by evaluation or database work.
- The evaluator holds no mutable state; compiled policies are immutable; the compiler cache is guarded by a lock and is bounded.
- One SQLAlchemy session and one transaction per request. SQLite uses WAL and a 30 s busy timeout; writers serialise at the database.
- A batch evaluates against **one policy snapshot** loaded at its start; a policy edit made mid-batch applies to the next call.
- Benchmarks are serialised by a process-wide lock (a second concurrent benchmark would corrupt both timings) and answer `409` when busy.

## Security measures (implemented)

Input validation and limits (body ≤ 6 MB, upload ≤ 5 MB, ≤ 500 conversations per batch, ≤ 1,000 turns, ≤ 5,000 characters per turn, restricted conversation-id charset); control-character stripping; parameterised ORM queries only; LIKE wildcards escaped; regex policy patterns restricted (no nested unbounded quantifiers, no inline flags, no empty matches, length cap) and clauses capped at 1,000 characters; CSV formula-injection neutralisation; security headers and a CSP on UI responses; safe error bodies (no stack traces or internals); structured logs that never include transcript text, with digit/e-mail masking as defence in depth; no credentials or secrets anywhere.

**Not implemented:** authentication/authorisation, encryption at rest, rate limiting, audit-log tamper protection.
