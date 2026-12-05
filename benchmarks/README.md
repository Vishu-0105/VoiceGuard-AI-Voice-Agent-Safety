# Benchmarks

`results/` holds the raw JSON written by the benchmark and adversarial commands. These are the *measured* outputs quoted in `docs/BENCHMARKS.md`, the README and `SUBMISSION.md`; they are never edited by hand.

| File | Produced by |
|---|---|
| `results/benchmark.json` | `make benchmark` (standard suite) |
| `results/stress.json` | `make benchmark-stress` (100,000 conversations) |
| `results/adversarial.json` | `make adversarial` |

Regenerate with the commands above. Numbers depend on the machine; see `docs/BENCHMARKS.md` for the environment they were taken on.
