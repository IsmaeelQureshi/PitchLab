# Performance benchmarks

Local medians on an Apple M1 with PostgreSQL 16 and Node.js 24.

| Operation | Baseline | Optimized | Change |
|---|---:|---:|---:|
| Team rankings API | 660 ms | 31 ms | 95.3% lower latency |
| Goal distribution for 22 shots | 54.85 ms | 0.356 µs | ~154,000× speedup |

**Team rankings.** Counting matches and shots separately preserved results across 396 checks. Each version served 48 timed requests to `/teams?limit=16` from one local client after warm-up.

**Goal probabilities.** Dynamic programming matched exhaustive enumeration of 4,194,304 outcomes within 10⁻¹⁰. Each timing is the median per call across 11 warmed-up batches using the same 22 shots.

## Reproduce

Use the project virtual environment, Node.js 20+, Docker Compose and a checkout with commit `fa0e98bd` in its history. Import matches into Docker first (see README). The runner copies the six tables into a temporary PostgreSQL instance and replaces the five saved results.

```sh
.venv/bin/python -m pip install pgserver==0.1.4
docker compose up -d --wait db
.venv/bin/python benchmarks/run.py verify compare dp
```
