# Performance benchmarks

Local medians on an Apple M1 with PostgreSQL 16 and Node.js 24. [Dataset and environment](results/environment.json)

| Operation | Baseline | Optimized | Change |
|---|---:|---:|---:|
| Team rankings API | [660 ms](results/api_before.json) | [31 ms](results/api_after.json) | 95.3% lower latency |
| Goal distribution for 22 shots | 54.85 ms | 0.356 µs | [~154,000× speedup](results/dp.json) |

**Team rankings.** Counting matches and shots separately preserved results across [396 checks](results/equivalence.json). Each version served 48 timed requests to `/teams?limit=16` from one local client after warm-up.

**Goal probabilities.** Dynamic programming matched exhaustive enumeration of 4,194,304 outcomes within 10⁻¹⁰. Each timing is the median per call across 11 warmed-up batches using the same 22 shots.

## Reproduce

Use a fresh checkout with commit `fa0e98bd` in its history and a running, [populated local database](../backend/README.md). From the project root, run the following to replace the five saved results.

```sh
.venv/bin/python benchmarks/run.py verify compare dp
```
