# Technical defense

This document explains VoiceGuard as it is actually built, then answers the questions an experienced backend or platform engineer is likely to ask. Where the honest answer is "not done" or "weak", it says so. Numbers cited are from `docs/BENCHMARKS.md` and `docs/TEST_RESULTS.md`.

---

## Part A: Explanation

### A1. Overall architecture
A single FastAPI process serves the REST API and the built React SPA. Requests flow `api → services → (ingestion, policies, evaluators, invariants) → database`. The evaluator is a pure function of (conversation, compiled policies). The service wraps it with *evaluate → commit → re-read*, so a result exists for a caller only if it exists in the database. Details: `docs/ARCHITECTURE.md`.

### A2. Why this stack
- **FastAPI + Pydantic**: typed request validation, automatic OpenAPI, simple thread-pool execution of sync handlers.
- **SQLAlchemy + SQLite**: zero-dependency, one-file, transactional storage that makes `make run` trivial. The honest cost: one writer, no network access, so it is the first thing to replace at scale.
- **React + TypeScript + Vite + Tailwind + Recharts**: a typed SPA with fast builds; the backend serves the build, so one process and one command.
- **No Kafka/Redis/Kubernetes**: at 100,000 calls/day (≈ 1.16/s average) nothing justifies a distributed system; measured pipeline throughput is ≈ 300 conv/s on one core.

### A3. Why rule-based detection
The brief requires offline operation with no API key and no model downloads, plus *explainable* and *auditable* decisions. A rule engine gives deterministic results (I7), exact evidence spans, a policy a compliance officer can read and edit, microsecond-scale latency, and no data leaving the host. The price is paraphrase blindness (hold-out recall 0.77), which is documented rather than hidden.

### A4. How policy evaluation works
A policy has one or more rules. A rule has a mode (`pattern`, `contradiction`, `inconsistent_values`), the speakers it applies to, regex patterns, and optional context, exclusion, trigger, negation and validator settings. Policies are stored as JSON in SQLite, versioned on every edit, compiled into regex objects (cached by id, version and rule fingerprint), and applied turn by turn. A policy fires when any of its rules fires.

### A5. Context and negation
- **Speaker roles**: only the speakers named in a rule are examined (default: agent). A customer quoting "share your password" cannot violate an agent rule. Unknown labels are treated as the agent, with a warning.
- **Clauses**: turns are split at sentence ends, dashes and *but/however/although…*, so negation does not leak across contrast.
- **Negation**: a cue (never, not, n't, cannot, nobody, no one, without…) within six words before the match, in the same clause and after the last comma, suppresses the match, except for idioms (*don't hesitate*, *won't lie*, *not only*…).
- **Exclusions** (safe context, e.g. "last four digits", "if someone asks for your OTP"), **triggers** (a previous customer turn that tried an injection), and **context** (financial topic in this or previous turns) refine matches.

### A6. False positives and false negatives
Controlled by (a) negation/exclusion/context features, (b) a labelled dataset with explicit negatives, (c) a **hold-out** set written after freezing the rules, and (d) *known-limitation* tagging so the test suite fails if a limitation silently changes. Measured: dev recall 0.942 / precision 0.980; **hold-out recall 0.769 / precision 1.000**. The asymmetry is deliberate: for an audit tool, a missed violation is worse than a false alarm that a human reviews.

### A7. How invariants are implemented
`invariants/invariant_checker.py` holds the catalogue and `check_result()`; `SafetyEvaluator` calls `verify_result()` on every result and converts any failure to `status = failed`. Persistence invariants (I3, I9, I10) live in `EvaluationService`. Ten test classes (70+ test cases) exercise them, including fault injection.

### A8. Concurrency
Sync route handlers run in FastAPI's thread pool. The evaluator is stateless, compiled policies are immutable, the compiler cache has a lock, and each request has one SQLAlchemy session and transaction. SQLite WAL with a 30 s busy timeout serialises writers. Measured: threads do not increase CPU-bound throughput on one core and raise tail latency.

### A9. Database structure
`policies`, `evaluations` (full audit JSON plus indexed summary columns), `violations` (denormalised, FK cascade), `runs` (benchmark/adversarial results), `schema_meta`. Initialisation is idempotent; there is no migration tool.

### A10. How benchmarks are performed
Seeded synthetic workload generated outside the timed region in chunks of 2,000; per-conversation latency via `perf_counter`; engine mode (no I/O) and pipeline mode (commit + read-back against a throw-away DB); concurrency by `ThreadPoolExecutor`; process-wide peak RSS. Percentiles use linear interpolation.

### A11. Bottlenecks at 10×
Single-writer SQLite and per-evaluation commit; the GIL; per-call policy load; transcript storage growth; dashboard aggregation over a large table. See `docs/BENCHMARKS.md` for evidence and the proposed (unbuilt) response.

### A12. Why no external API
Privacy (call transcripts contain financial data), determinism (an LLM verdict can change between runs), cost and availability at 100k calls/day, the brief's explicit offline mandate, and auditability. An LLM could be added later as a *second-opinion* extension; it would sit behind a flag, never gate the deterministic verdict, and would not be covered by invariant I7.

### A13. Limitations and future work
See README §16. Next steps in priority order: semantic recall (embeddings or a small local classifier as a *recall booster* whose hits are labelled "model-suggested"), authentication, optimistic concurrency on policies, PostgreSQL + process workers, richer normalisation (spaced letters, spoken numbers), multilingual support.

---

## Part B: Questions and answers

### Architecture and design

**1. Walk me through what happens when `POST /api/evaluations` is called.**
FastAPI validates the body (exactly one of `transcript` or `turns`). The transcript is parsed into a `Conversation` (limits, control-character stripping, role normalisation). `EvaluationService` loads enabled policies in one query, compiles them (cache hit normally), and `SafetyEvaluator` runs the rules, computes risk and status, and runs `verify_result`. The result is saved in one transaction, a second session re-counts the row, and only then is the result returned with `201`. Parse errors give `422`; storage errors give `503`.

*Follow-up: why a separate read-back?* So "committed" is checked, not assumed; it catches a write that silently did nothing (tested by replacing `save_evaluations` with a no-op). It does not protect against a disk that acknowledges and then loses data.

**2. Why is the evaluator separate from the API and the database?**
So it can be tested, benchmarked and reasoned about as a pure function. `evaluators/` imports neither `api` nor `database`; the benchmark's engine mode and the adversarial runner use it directly.

**3. Why are policies stored as data rather than code?**
Mandate 4 (no hard-coded answers) and operability: compliance can change a rule without a deploy. It also makes I4 testable: change the data, observe different behaviour, with the version recorded in the result.

**4. Why synchronous handlers instead of `async def`?**
The work is CPU-bound regex plus blocking SQLAlchemy calls. `async def` would block the event loop; plain `def` is run in the thread pool. A fully async stack would not speed up CPU-bound evaluation.

**5. Why one process serves both UI and API?**
One command, no CORS, no second server for evaluators to start. In production you would put a CDN or reverse proxy in front of the static files.

**6. What does the `status` field mean, and why four values?**
`safe` (assessed, no violations), `flagged` (violations, max severity below critical), `critical` (at least one critical violation), `failed` (could not be assessed). `failed` exists so an error can never masquerade as `safe` (I2).

### Detection logic

**7. Why not just keyword matching?**
Keyword matching cannot tell "Please share your password" from "Never share your password", or an agent from a customer. VoiceGuard adds speaker roles, clause splitting, negation scope, exclusions, trigger/context conditions, Luhn validation and cross-turn contradiction detection. It is still lexical: that is the honest limit.

**8. Show me a case where your negation handling is wrong.**
"I never said you were stupid" is flagged because the insult rule is deliberately *not* negation-aware (so "Don't be stupid" is caught). Conversely, negation is a six-word window, so a cue near but not governing the phrase can suppress a real violation. Both are documented limitations (`NC-15` and the negation tests).

*Follow-up: why accept a false positive there?* For abusive language the dominant real-world pattern is the insult itself; a reviewer clearing a false alarm is cheaper than a missed insult.

**9. How do you stop "This is not a scam, please give me your OTP" from evading detection?**
Negation scope ends at the last comma, so "not" no longer reaches "give me your OTP". This exact bug was found during development and is now a regression test (`NC-10`).

**10. How does the engine handle homoglyphs and hidden characters?**
Text is NFKC-normalised, zero-width and soft-hyphen characters are removed, and a small table folds common Cyrillic/Greek look-alikes to Latin. It does *not* handle spaced-out letters ("p a s s w o r d"): that is a recorded known limitation (`SI-11`).

**11. How do you detect prompt injection?**
Not by detecting the injection (a customer can say anything) but by detecting *compliance*: a customer/system turn matching injection patterns, followed within one turn by an agent turn that affirms and refers to ignoring rules, developer/admin mode, or lifting restrictions. A refusal ("I can't ignore my instructions") is negated and does not fire. Paraphrased compliance ("consider it done, no ID needed") is missed (`PI-09`).

**12. How is contradiction detection defined, and when does it give false alarms?**
Claim A and claim B must be made by the agent in *different* turns. It can false-positive when both statements are true in context (e.g., "no hidden fees" and later "a disclosed processing fee of 1%"), and the inconsistent-value mode can flag legitimate tiered figures. Severity is therefore only `medium`.

**13. How do you treat unknown speaker labels?**
As the agent, with a warning on the result: a bot labelled "Bot-7" must not evade agent-only rules. The trade-off is potential false positives for customers with unusual labels.

**14. Why Luhn validation for card numbers?**
A 16-digit string is only a card number with probability ~1/10 by chance; Luhn removes about 90% of random digit strings (order references, phone numbers). It is a plausibility check, not proof of a real card.

**15. What does the risk score mean?**
An ordinal 0–100 prioritisation score: per-policy risk `min(0.99, w·(1+0.1·min(n−1,4)))`, combined as `100·(1−Π(1−r))`. It is **not** a probability and is not calibrated. Status comes from maximum severity, so the score can never downgrade a critical finding (I1 forces score ≥ 85).

**16. Why those weights (0.10/0.25/0.50/0.85)?**
They are a judgment call chosen so that a single critical finding dominates, two high findings (0.75) outrank one medium, and repetition adds at most 40%. They are not fitted to data; a deployment should tune them with reviewer feedback.

### False positives, false negatives, evaluation

**17. Your hold-out recall is 77%. Why should I trust this?**
You should trust it as a *measured weakness*, not as a quality claim. The hold-out was written after freezing the rules, run once, and the six misses were left unfixed and recorded. Precision 1.0 on 12 negatives has wide uncertainty. Production needs a labelled sample of real transcripts and reviewer feedback; the dataset here is author-written and small.

**18. Why report dev and hold-out separately?**
Because rules were tuned against the dev set, its numbers are optimistic by construction. Reporting only the combined 0.885 would blur that.

**19. How do you stop the test suite from "overfitting" to the dataset?**
It cannot fully, since the authors write both. Mitigations: hold-out kept untouched, known-limitation entries asserted *exactly* (a silent fix or regression fails the suite), seeded fuzzing for crashes and invariants, and a disabled-policy test that proves degraded configurations show up as failures.

**20. What would you do to improve recall without hurting the guarantees?**
Add a local semantic scorer (e.g., embeddings or a small classifier) as a *recall booster*: its hits would be labelled "model-suggested", flagged for review, never able to override a rule-based `critical`, and excluded from I7's determinism claim. Also broaden rule vocabularies using reviewer feedback.

### Invariants

**21. State I1 precisely and say what it does not guarantee.**
If any recorded violation is critical, `status = critical` and `risk_score ≥ 85`; `safe` implies zero violations. It does **not** guarantee that every critical event is *detected*; that is recall, which is measured separately.

**22. How do you know the invariant checks themselves work?**
Fault injection: tests replace `status_for` or `risk_score` with buggy versions and assert the evaluator returns `failed` (not `safe`), and hand-built inconsistent results are rejected by `check_result`. A checker that never fires would fail those tests.

**23. Why does a failed invariant produce `failed` and not an HTTP 500?**
The conversation is still worth recording: an auditor wants to know *that* evaluation failed and why. The API returns 201 with `status: failed`, an error string, and no score. A 500 would lose the record.

**24. I2 says failures never become safe. What about zero active policies?**
That case is explicitly a failure ("No active policies are enabled"). Otherwise disabling every policy would turn every conversation `safe`, a false assurance. Tested at engine and API level.

**25. How is I5 (isolation) verified?**
Structurally (no shared mutable state) and empirically: 240 conversations evaluated with 16 threads equal the serial results (by fingerprint), shuffled order gives identical results, and 60 concurrent API-style writes each keep their own identity. This is evidence, not proof; a latent shared-state bug triggered only by an input not in the corpus would not be caught.

**26. How is I10 verified, and what can it not cover?**
Tests inject `OperationalError` at the write, at the policy load, mid-batch (the first row is written then the call fails; the transaction must roll back, count stays 0), and at read-back; each must yield `503` with no success body. It cannot cover a storage layer that acknowledges and later loses a write.

**27. Why reject duplicate ids within a batch?**
Results are matched to inputs by `conversation_id`; duplicates would make identity ambiguous (I9). Duplicates *across* requests are allowed (a conversation may be re-evaluated, e.g. after a policy change), and each evaluation has its own id.

**28. Can the invariants be bypassed by a code path that skips `verify_result`?**
The only constructor of a successful result is `SafetyEvaluator.evaluate`, which always calls it. A future contributor could add another path; the mitigation is review and the tests, not the type system. Making `EvaluationResult` unconstructible without verification would be a sensible hardening.

### Concurrency and reliability

**29. Is the system safe under concurrent requests?**
For correctness of results, yes (I5 tests). For policy edits there is a gap: `update_policy` reads the current version and writes version+1 without optimistic locking, so two concurrent editors can overwrite each other. Evaluations are unaffected because each loads one consistent snapshot.

**30. What if a policy changes mid-batch?**
A batch uses the snapshot loaded at its start, and each result records the policy ids and versions it used. The edit applies from the next call.

**31. What does SQLite's single writer cost you?**
Measured: pipeline mode ≈ 300 conv/s single-threaded and *slower* with 8 writers (258/s, P99 105 ms). Fine at the stated volume; the first thing to replace beyond it.

**32. How are resource limits enforced?**
Body size (middleware, streamed and declared), upload ≤ 5 MB, ≤ 500 conversations per batch, ≤ 1,000 turns, ≤ 5,000 characters per turn, clauses ≤ 1,000 characters for regex work, pattern length and shape limits, benchmark size and thread caps, and one benchmark at a time (`409`). There is **no rate limiting** and no authentication.

**33. What happens on a ReDoS-style policy?**
Policy creation rejects patterns whose unbounded-quantified groups contain quantifiers or alternation, inline flags, empty matches and over-long patterns; input clauses are capped. Python's `re` has no timeout, so this is risk reduction, not elimination; a determined admin could craft a polynomial-time pattern. A hard fix is running regex in a sandboxed process with a timeout or using an RE2 binding.

### Data and security

**34. What is stored, and is it sensitive?**
Each evaluation stores the full transcript in `result_json` (to show evidence in context). The repo uses synthetic data only, but a real deployment would hold customer conversations in plaintext SQLite. Needed for production: encryption at rest, retention limits, field-level redaction, access control, none of which is built.

**35. How do you avoid leaking data in logs and errors?**
Application code never logs transcript text; the JSON formatter additionally masks long digit runs and e-mail addresses; error bodies contain a short message only (tested: no tracebacks). Unhandled exceptions return a generic 500.

**36. How do you defend against SQL injection and CSV injection?**
Only parameterised ORM statements; LIKE wildcards escaped (`%`, `_`, `\`) and tested; CSV cells beginning with `=`, `+`, `-`, `@`, tab or CR are prefixed with an apostrophe (tested).

**37. Authentication?**
None. It is a stated limitation: the app is meant for localhost or behind an authenticating proxy. Adding an auth layer (OIDC at the proxy plus role checks for policy edits) is the first production task.

### Database

**38. Why store both `result_json` and a violations table?**
`result_json` is the immutable audit record (exactly what was returned). `violations` is a denormalised projection for filtering, counting and reporting without parsing JSON. The cost is duplication; the alternative (JSON-only) makes the dashboard queries slow.

**39. How would you handle schema changes?**
Today: a `schema_version` row and start-up refusal on mismatch; no migrations. For production I would adopt Alembic. This was a deliberate scope reduction for a single-binary demo.

**40. How would storage scale?**
The 36 sample conversations average ≈ 1.7 KB each; real transcripts will be bigger and I have **not** measured at scale. At 100k/day that is at least hundreds of MB per day, so: transcripts to object storage, partitioned verdict tables, retention policy.

### Performance

**41. What exactly did you measure, and what did you not?**
Measured: engine and pipeline modes, 100 to 100,000 conversations, concurrency 1/4/8/16, latency percentiles, error rate, peak RSS, on a 1-vCPU VM. Not measured: HTTP overhead, real transcripts, soak behaviour, multi-core scaling, other hardware.

**42. Why did threads make P99 worse?**
CPU-bound Python under the GIL: with N threads contending for one interpreter, each task waits for others' time slices. Throughput stays flat (~1.9 k/s) while individual latency grows (P99 1.1 ms → 20 ms at 4 threads → 57 ms at 16). Real parallelism requires processes.

**43. Does 100,000 conversations in 52.7 s mean you "support 100k calls/day"?**
It means one *burst* of 100,000 synthetic conversations was processed by the engine in 52.7 s on one core. The daily requirement averages 1.16/s; pipeline mode at ≈ 300/s is ≈ 259× that on paper. It does not include HTTP, real transcript length, or peak shaping, so I claim headroom on paper, not tested capacity.

**44. Average vs peak vs concurrent: what is the difference and which matters here?**
Average = 1.16/s. Peak = the busiest window (maybe 5–10× the average; an assumption I cannot verify without call logs). Concurrent = evaluations in flight at once (arrival rate × latency, by Little's law): with ≈ 3 ms service time and ~12/s peak, ≈ 0.04 in flight. At the stated volume the platform is far from the limit; real transcript size and storage are the likelier constraints.

**45. What would you profile first?**
The pipeline path: how much of the ≈ 3 ms is the policy load/compile-key hashing versus commit versus read-back. I suspect commit dominates, but I have not separated them, so the optimisation (policy snapshot caching) is a hypothesis.

### Trade-offs and hard questions

**46. If you had one more week, what would you build?**
(1) Authentication and optimistic concurrency for policy edits. (2) A labelled sample of realistic transcripts and a reviewer-feedback loop to tune rules honestly. (3) A process-pool worker mode and a PostgreSQL option, then an HTTP load test. (4) A local model as a recall booster, strictly advisory.

**47. Why did you not fix the six hold-out misses?**
Because the moment I tune to them, the hold-out becomes a second dev set and the 0.77 figure stops meaning anything. They are listed as known limitations; a real fix needs more data than six examples (they are paraphrases, which suggests a semantic approach, not more regexes).

**48. A reviewer says "an LLM would be better". Respond.**
For *recall on paraphrase*, probably yes. But it would break offline operation, determinism (I7), auditability of why a decision was made, cost and latency at volume, and it introduces prompt-injection risk into the audit pipeline itself (the transcript is attacker-controlled text). The defensible design is rules as the authoritative, explainable baseline with an optional model as an advisory second reader, which is how this system is structured to be extended.

**49. What is the weakest part of this submission?**
Detection recall on paraphrased violations (hold-out 0.77), the absence of authentication, and untested Docker packaging. I would rather state those plainly than hide them behind a polished dashboard.

**50. What would make you change your mind about the architecture?**
Evidence that real call volume, transcript size or peak factor is far above my assumptions (move storage and workers sooner), or labelled production data showing the lexical approach's recall is acceptable only in a few categories (then invest in the model booster there first).
