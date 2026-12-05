# Benchmarks

All figures below were **measured** by `make benchmark` / `make benchmark-stress` on the machine described next, and are stored verbatim in `benchmarks/results/*.json`. Nothing here is estimated unless explicitly labelled as arithmetic.

## Environment

| | |
|---|---|
| Interpreter | CPython 3.12.3 |
| Platform | Linux-6.18.44-fc-v1252-x86_64-with-glibc2.39 |
| Architecture | x86_64 |
| CPU cores visible | **1** (a small cloud VM) |
| Workload seed | 20240601 (deterministic; conversation *i* depends only on seed and *i*) |

## Workload

Synthetic conversations from `adversarial/scenario_generator.py`: 3–12 customer/agent exchanges (6–24 turns) assembled from short templated sentences, with 1–2 injected violating agent lines in 20% of conversations. Real call transcripts are likely longer and more varied; per-conversation cost scales with turns and text length, so **real-workload latency will be higher than shown here**.

Modes:
- **engine**: pre-built `Conversation` objects → rules → risk → invariant checks. No parsing, no database, no HTTP.
- **pipeline**: the full evaluate → persist → read-back path (`EvaluationService.evaluate_conversation`) against a throw-away SQLite file: one policy-load query, one commit and one read-back query per conversation. No HTTP.

Timing method: conversations are generated in chunks of 2,000 *outside* the timed region; per-conversation latency is measured inside the worker with `perf_counter`; total time is the sum of chunk wall-clock times (so it includes thread scheduling for concurrent runs). Peak RSS is the whole process's high-water mark (`ru_maxrss`), not a per-run delta.

## Results

| Workload | Mode | Threads | Conversations | Total s | Conv/s | Mean ms | P50 ms | P95 ms | P99 ms | Max ms | Error rate | Peak RSS MB |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| small | engine | 1 | 100 | 0.0527 | 1,896.1 | 0.5257 | 0.5176 | 0.7929 | 0.8633 | 0.9344 | 0.00% | 51.6 |
| medium | engine | 1 | 1,000 | 0.5395 | 1,853.4 | 0.5379 | 0.528 | 0.8942 | 1.0827 | 1.2355 | 0.00% | 52.8 |
| large | engine | 1 | 10,000 | 5.2662 | 1,898.9 | 0.5249 | 0.5168 | 0.8318 | 1.0789 | 2.2928 | 0.00% | 57.7 |
| concurrent-4 | engine | 4 | 10,000 | 5.3127 | 1,882.3 | 2.0909 | 0.5398 | 12.817 | 20.4748 | 32.3366 | 0.00% | 59.3 |
| concurrent-16 | engine | 16 | 10,000 | 5.7347 | 1,743.8 | 8.2804 | 0.6586 | 36.464 | 56.7824 | 107.6681 | 0.00% | 59.8 |
| pipeline-with-database | pipeline | 1 | 2,000 | 6.6641 | 300.1 | 3.3247 | 3.2001 | 3.8177 | 8.7703 | 46.4983 | 0.00% | 63.0 |
| pipeline-concurrent-8 | pipeline | 8 | 2,000 | 7.7577 | 257.8 | 30.724 | 26.0723 | 72.4788 | 105.1063 | 289.8557 | 0.00% | 70.0 |
| stress-100k | engine | 1 | 100,000 | 52.6742 | 1,898.5 | 0.525 | 0.5188 | 0.8183 | 1.0271 | 5.6497 | 0.00% | 61.9 |

Outcome of the 100,000-conversation stress run (a sanity check that the engine is doing real work, not a quality claim): {'safe': 80174, 'flagged': 12408, 'critical': 7418}.

## What the numbers show

1. **Engine throughput is flat across sizes** (≈ 1.85–1.90 k conv/s from 100 to 100,000 conversations) with no growth in latency or memory (peak RSS 51 → 62 MB across the stress run).
2. **The 100,000-conversation run completed in 52.6742 s** on one core with zero errors. This is a real, executed run of the stated volume, in a single burst, in engine mode.
3. **Adding threads did not help and hurt tail latency.** With one core and Python's GIL, 4 threads gave the same throughput but P99 rose from ≈ 1.1 ms to ≈ 20 ms; 16 threads gave P99 ≈ 57 ms. The extra latency is queueing, not computation. A CPU-bound Python engine needs processes, not threads, to use more cores (not built here).
4. **Persistence dominates the pipeline path**: 300.1 conv/s versus ≈ 1,900 for the engine alone. A commit per evaluation (plus the per-call policy load, which has *not* been profiled separately) costs about 3 ms. 8 concurrent writers made things worse (SQLite serialises writers).

## Average vs peak vs concurrent: putting 100,000 calls/day in context

- **Average rate:** 100,000 ÷ 86,400 s ≈ **1.16 calls/s**.
- **Peak rate:** traffic is not uniform. Business-hour peaks of several times the average (say 5–10×, ≈ 6–12 calls/s) are plausible but are an *assumption*, not a measurement; the real peak factor must come from call logs.
- **Concurrent processing:** how many evaluations are *in flight* depends on arrival rate × service time (Little's law). At 12 calls/s and a measured ≈ 3 ms pipeline latency that is well under one evaluation in flight on average. Concurrency matters for bursts and for slower real transcripts, not for this synthetic mean.
- **Arithmetic extrapolation (not a tested capacity claim):** 300.1 conv/s in pipeline mode is ≈ 259× the average rate and ≈ 26× a 10× peak. Even at 10× longer real transcripts and a 10× peak, the measured per-core pipeline rate would still exceed the requirement on paper. Paper is not proof: **the HTTP layer, real transcript sizes, disk behaviour under a long run, and multi-hour soak behaviour were not measured.**

## Bottlenecks at 10× (≈ 1M conversations/day) and the proposed response

| Bottleneck | Evidence | Proposed change (not implemented) |
|---|---|---|
| SQLite single writer, synchronous commit per evaluation | pipeline ≈ 300.1 conv/s vs engine ≈ 1,898; 8 writers slower than 1 | PostgreSQL, batch inserts, connection pool; partition tables by day |
| GIL: threads cannot use more cores | concurrent-4/16 show no throughput gain and worse P99 | process pool or several stateless worker processes behind a load balancer |
| Per-call policy load and compile-key hashing | not profiled separately (hypothesis) | in-process policy snapshot keyed by a version counter, invalidated on policy writes |
| Transcript storage growth (`result_json`) | ≈ 1.7 KB per short sample conversation | transcripts to object storage; DB keeps verdicts, indexes, pointers; retention policy |
| Dashboard aggregation queries over a growing table | not measured at scale | pre-aggregated daily rollups |
| No backpressure on bursts | by design (synchronous API) | bounded queue + workers **only if** bursts exceed capacity; Kafka/Redis are not justified at this volume |

## Reproduce

```bash
make benchmark           # standard suite -> benchmarks/results/benchmark.json
make benchmark-stress    # 100,000 conversations -> benchmarks/results/stress.json
```
Results vary run to run by a few percent; the machine matters more than anything else.
