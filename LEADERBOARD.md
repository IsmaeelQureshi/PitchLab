# Integrated team leaderboard

The [backend](backend/analytics.py) counts home and away fixtures separately, groups shots by team, then joins those totals to the teams that played. It retains teams with no shots, preserves null rates, and uses unrounded rates and xG for ordering. Player rankings and match histories retain their existing SQL.

## Local HTTP comparison

Default first 16 teams, ordered by goals. Baseline query from `fa0e98bd`, followed by the integrated route on the same disposable PostgreSQL copy. Each variant used a fresh Uvicorn process, one warm-up wave per client count, and three batches of 16 requests at each level. Timings include HTTP, database access, serialization and response decoding. P95 uses nearest rank. No cloud traffic. Fixed execution order and local cache state can affect the comparison.

| Clients | Median before → after (ms) | Reduction | p95 before → after (ms) | Reduction | Requests/s before → after | Errors before / after |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 660.19 → 31.13 | 95.3% | 787.45 → 33.31 | 95.8% | 1.48 → 31.89 | 0 / 0 |
| 4 | 804.72 → 48.89 | 93.9% | 941.65 → 54.35 | 94.2% | 4.87 → 78.94 | 0 / 0 |
| 8 | 1268.00 → 92.45 | 92.7% | 1397.23 → 138.54 | 90.1% | 6.07 → 77.43 | 0 / 0 |

## Correctness

Compared all 354 team rows field by field and in order for each of the six sort keys. All 396 API comparisons against filtered slices of the original rankings passed. The matrix combines six sorts, 11 search inputs (empty, whitespace, partial, mixed case, Unicode, punctuation and absent names) and six pagination scenarios, including past the last row. This exercises representative inputs, not every possible string. Filtered and paginated requests were checked for correctness. The speedup above applies to the default page only.

## Updated API measurements

Each cell lists median ms / p95 ms / requests per second for 48 measured requests.

| Route | 1 client | 4 clients | 8 clients | Errors |
|---|---:|---:|---:|---:|
| `/competitions` | 7.65 / 8.19 / 129.10 | 10.20 / 12.05 / 376.80 | 14.09 / 23.32 / 437.77 | 0 |
| `/competitions/43/seasons/106/matches` | 10.37 / 12.35 / 89.10 | 27.58 / 36.63 / 137.57 | 51.11 / 68.53 / 133.22 | 0 |
| `/matches/3869685/shots` | 4.36 / 5.01 / 225.42 | 6.86 / 9.40 / 529.24 | 10.62 / 17.84 / 587.07 | 0 |
| `/matches/3869685/summary` | 4.06 / 4.68 / 240.08 | 5.70 / 7.79 / 640.04 | 12.26 / 29.62 / 439.27 | 0 |
| `/players?limit=16` | 143.82 / 162.24 / 6.83 | 158.78 / 222.93 / 22.99 | 292.44 / 359.88 / 26.11 | 0 |
| `/teams?limit=16` | 31.13 / 33.31 / 31.89 | 48.89 / 54.35 / 78.94 | 92.45 / 138.54 / 77.43 | 0 |
| `/players/5503/matches?limit=16` | 15.68 / 16.12 / 63.61 | 17.59 / 19.91 / 221.01 | 26.66 / 40.49 / 254.80 | 0 |
| `/teams/779/matches?limit=16` | 7.46 / 8.17 / 132.63 | 9.38 / 11.03 / 408.76 | 13.56 / 22.54 / 464.85 | 0 |

Three fresh-process launches to the first match summary response had median latency 315.58 ms. Baseline startup includes benchmark code injection, so it is excluded from the speedup calculation.

[Baseline HTTP](benchmarks/results/api_before.json) • [Updated HTTP](benchmarks/results/api_after.json) • [Equivalence cases](benchmarks/results/equivalence.json) • [Original plan](benchmarks/results/plan_before.json) • [New plan](benchmarks/results/plan_after.json)

## Reproduce

Follow the [environment setup](BENCHMARKS.md#reproduce) with local PostgreSQL populated. The local Git history must contain the baseline commit. Run from the project root.

```sh
.venv/bin/python benchmarks/run.py verify compare tests
.venv/bin/python benchmarks/comparison_report.py
```
