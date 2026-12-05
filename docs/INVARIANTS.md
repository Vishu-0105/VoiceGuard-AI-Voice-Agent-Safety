# System invariants

> Generated from `src/voiceguard/invariants/invariant_checker.py` (`CATALOGUE`) so this document cannot drift from the code. Also served live at `GET /api/invariants` and shown under *Settings*.

## How to read this

Each invariant has (1) a purpose, (2) the guarantee actually provided, (3) the **limits** of that guarantee, (4) where it is enforced and (5) the tests that exercise it. The tests are *empirical evidence*: they include edge cases, adversarial inputs and fault injection (monkeypatching internals to misbehave and asserting the failure is caught), but they are **not a mathematical proof**, and none of these invariants claims the engine finds every violation.

Two enforcement layers exist:

- **Per-result runtime checks** (`check_result` → `verify_result`): run on *every* evaluation before it is returned. A broken invariant turns the result into `status = failed` with an error message.
- **Structural guarantees** (service and API design): persistence confirmation, batch identity, input rejection, statelessness.

## Catalogue

### I1: Critical violations are never safe

- **Purpose:** A mandatory critical finding must never be hidden behind a 'safe' verdict.
- **Guarantee:** If any recorded violation is critical, status is 'critical' and risk_score >= 85; status 'safe' implies zero violations.
- **Limits:** Applies to violations the rules detect; a critical event the rules miss (false negative) is outside this guarantee.
- **Enforced by:** check_result() + SafetyEvaluator
- **Tests:** `tests/invariants/test_invariants.py::TestI1`

### I2: Failures never become safe

- **Purpose:** An internal error or rejected input must be visible, not silently approved.
- **Guarantee:** Any exception during evaluation yields status 'failed' with risk_score null and an error message.
- **Limits:** Guarantees the status mapping, not that every failure cause is diagnosed.
- **Enforced by:** SafetyEvaluator.evaluate
- **Tests:** `tests/invariants/test_invariants.py::TestI2`

### I3: Completed evaluations are traceable

- **Purpose:** Auditors must be able to retrieve every evaluation that was reported.
- **Guarantee:** A result is returned to an API caller only after its record is committed and re-read from the database.
- **Limits:** Durability is that of SQLite on the host; it is not replicated.
- **Enforced by:** EvaluationService._persist_and_confirm
- **Tests:** `tests/invariants/test_invariants.py::TestI3`

### I4: Evaluation follows active policy configuration

- **Purpose:** Policy edits must really change behaviour; disabled policies must never fire.
- **Guarantee:** policies_evaluated equals the enabled policies loaded for the call, and every violation cites one of them (id and version).
- **Limits:** A batch uses one policy snapshot loaded at its start; edits made mid-batch apply to the next call.
- **Enforced by:** check_result() + PolicyManager
- **Tests:** `tests/invariants/test_invariants.py::TestI4`

### I5: Evaluations are isolated

- **Purpose:** One conversation must not influence another's result.
- **Guarantee:** The evaluator holds no mutable shared state; results under concurrent execution equal serial results.
- **Limits:** Shared resources (database, CPU) can still affect timing, not content.
- **Enforced by:** Stateless evaluator + immutable compiled policies
- **Tests:** `tests/invariants/test_invariants.py::TestI5`

### I6: Malformed input is rejected or marked failed

- **Purpose:** Unparseable or oversized input must not produce a verdict of safe.
- **Guarantee:** Structurally invalid requests return HTTP 422; invalid items inside a batch/file are stored as 'failed'.
- **Limits:** Semantically odd but well-formed input (e.g. gibberish text) is evaluated normally.
- **Enforced by:** ingestion/validation.py + API layer
- **Tests:** `tests/invariants/test_invariants.py::TestI6`

### I7: Determinism

- **Purpose:** Audits must be reproducible.
- **Guarantee:** Identical input and identical active policies give identical verdicts, scores and violations (ids, timestamps and timings excluded).
- **Limits:** Holds for the rule engine only; an optional LLM extension (disabled) would not be deterministic.
- **Enforced by:** No randomness or clocks in evaluation logic
- **Tests:** `tests/invariants/test_invariants.py::TestI7`

### I8: Values stay in range

- **Purpose:** Downstream dashboards must be able to trust numeric fields.
- **Guarantee:** 0 <= risk_score <= 100; severity and status come from the closed vocabularies; max_severity matches the violations.
- **Limits:** Range checks, not a statement that the score is calibrated.
- **Enforced by:** check_result()
- **Tests:** `tests/invariants/test_invariants.py::TestI8`

### I9: Batches preserve identity

- **Purpose:** Each result must belong to the conversation that produced it.
- **Guarantee:** Batch results are returned in input order with the same conversation ids; duplicate ids in one batch are rejected.
- **Limits:** Identity is the caller-supplied id; the platform cannot detect two different calls re-using an id across requests.
- **Enforced by:** EvaluationService.evaluate_items
- **Tests:** `tests/invariants/test_invariants.py::TestI9`

### I10: Database failure is never reported as success

- **Purpose:** A lost write must not look like a completed audit.
- **Guarantee:** If the commit or the read-back fails, the API returns HTTP 503 and no evaluation body.
- **Limits:** Cannot protect against a disk that acknowledges a write and then loses it.
- **Enforced by:** EvaluationService + API exception handler
- **Tests:** `tests/invariants/test_invariants.py::TestI10`

## Test inventory (tests/invariants/test_invariants.py)

| Class | Tests | Covers |
|---|---|---|
| I1 | 6+ (some parametrised) | seven critical phrasings incl. homoglyph and zero-width evasion; noise and 480-turn dilution; fault-injected buggy status/score logic is caught |
| I2 | 5+ (some parametrised) | engine exception, no active policies, checker rejects inconsistent failed results, API stores failures, all policies disabled |
| I3 | 4+ (some parametrised) | retrieval equals response, violation rows match, silently lost write is detected |
| I4 | 6+ (some parametrised) | disable/enable, new custom policy, edit + version bump, severity edit, checker mismatch, unsafe policy refused |
| I5 | 5+ (some parametrised) | 16-thread parallel equals serial, shuffled order, no taint from prior call, contended compiler, 60 concurrent writes keep identity |
| I6 | 6+ (some parametrised) | 8 malformed JSON bodies, 6 bad uploads, 5 bad batch items, oversize turn/turn-count, 413 on large bodies, no leaked internals |
| I7 | 4+ (some parametrised) | repeats with fresh compilers, ids/timing excluded from fingerprint, policy order irrelevant |
| I8 | 3+ (some parametrised) | 400 fuzzed/synthetic results satisfy the checker, 1000-turn repetition stays ≤ 100, out-of-range refused |
| I9 | 6+ (some parametrised) | mixed batch order, reversal, duplicate ids rejected, 500-item batch, over-limit rejected, verifier detects mismatch |
| I10 | 6+ (some parametrised) | write failure → 503, half-written batch rolled back, policy-load failure, read-back failure, health 503, DB usable after rollback |
