# PitchLab performance evaluation

Baseline application revision `fa0e98bd`. The SQL and API tables below document the original workload. The test counts cover the updated backend. See the [integrated leaderboard report](LEADERBOARD.md) for current latency and correctness results. Local snapshot only. All times below are measured wall time. A positive reduction means faster. Ratios divide the baseline median by the comparison median. Percentiles use nearest rank and medians average the middle pair for even counts.


## Findings

- The main bottleneck was team rankings. At one client the warm API median was 654.4 ms. An initial SQL prototype reduced the query median by 95.9% while preserving the full default leaderboard. The [follow-up](LEADERBOARD.md) covers all sorts, search and pagination.
- Six workers brought the delayed replay down from 1.460 to 0.530 s. With memory inputs the six-worker gain was only 5.6%. Benchmark with representative latency before tuning worker count.
- The indexed schema cut the median single-match shot query by 96.2% but regressed team rankings and name search. Inspect plans by workload.
- All 1,152 warm HTTP requests completed with 0 errors. The test suite passed 29 cases.

## Scope and environment

The JavaScript dashboard computes shot probabilities locally. Vercel proxies data requests to FastAPI. Psycopg opens connections to PostgreSQL for queries and match storage. A Python worker pool imports StatsBomb fixtures. Tests below use local Uvicorn and a disposable database. No deployed services were load-tested.

- Apple M1, 8 logical CPUs, 8 GiB RAM, macOS-26.5.2-arm64-arm-64bit.
- Python 3.12.4, Node v24.24.0, PostgreSQL 16.2. Versions and server configuration in [environment.json](benchmarks/results/environment.json).
- 6 PostgreSQL tables, 24 competitions, 80 competition-season pairs and 8 data routes from OpenAPI. Static files, docs and HTML aliases are excluded.

| Table | Verified rows |
|---|---:|
| appearances | 113,660 |
| fixtures | 3,961 |
| matches | 3,961 |
| players | 9,912 |
| shots | 100,864 |
| teams | 354 |

## Ingestion

12 fixed matches from the 2022 World Cup, selected by the largest match IDs at the pinned revision. The timed region covers thread creation, reading raw JSON, parsing, validation, normalization and per-match transactional writes through the real importer. Each run starts with empty tables in a dedicated schema. The clock excludes catalog discovery, fixture metadata upserts, initial download, truncation and result checks. The serial path calls the same function directly. All runs verify the match count and identical ordered shot rows.

Memory mode wraps cached bytes in HTTPX responses. HTTP mode serves the same bytes on loopback with a **synthetic 75 ms wait per file** before transfer. This measures latency hiding under controlled conditions, not public internet performance. Seed 42 shuffles worker counts each round. One warm-up round per mode and five measured rounds. Rates use the median run duration. Raw seconds and rates for every run, including warm-up rep 0, are in [ingest.json](benchmarks/results/ingest.json) and file hashes in [inputs.json](benchmarks/results/inputs.json).

| Mode | Workers | Median s | Matches/s | Shots/s | Reduction | Speedup |
|---|---:|---:|---:|---:|---:|---:|
| memory | 1 | 0.3591 | 33.42 | 816.0 | 0.0% | 1.00× |
| memory | 2 | 0.3216 | 37.32 | 911.2 | 10.4% | 1.12× |
| memory | 4 | 0.3296 | 36.40 | 888.9 | 8.2% | 1.09× |
| memory | 6 | 0.3388 | 35.42 | 864.7 | 5.6% | 1.06× |
| http75 | 1 | 1.4601 | 8.22 | 200.7 | 0.0% | 1.00× |
| http75 | 2 | 0.8905 | 13.48 | 329.0 | 39.0% | 1.64× |
| http75 | 4 | 0.6165 | 19.46 | 475.2 | 57.8% | 2.37× |
| http75 | 6 | 0.5300 | 22.64 | 552.8 | 63.7% | 2.75× |

Median elapsed seconds for 12 matches and 293 shots per run. Shorter is better.

```text
memory  1 worker(s) █████████ 0.359
memory  2 worker(s) ████████ 0.322
memory  4 worker(s) ████████ 0.330
memory  6 worker(s) ████████ 0.339
http75  1 worker(s) ████████████████████████████████████ 1.460
http75  2 worker(s) ██████████████████████ 0.891
http75  4 worker(s) ███████████████ 0.617
http75  6 worker(s) █████████████ 0.530
```

Fastest observed memory median was 0.3216 s with 2 worker(s).

Fastest observed http75 median was 0.5300 s with 6 worker(s).

## PostgreSQL

The indexed side is a fresh copy using backend/schema.sql. The control uses CREATE TABLE AS copies without indexes **or constraints**. No indexes are removed. Primary keys, uniqueness and foreign-key information can influence planning, so these are schema comparisons. Both sides were analyzed and queried over the same open Unix-socket connection with automatic prepared statements off. Output rows were compared before timing. Timing includes planning, execution, transfer and Psycopg decoding, excluding connection setup. Each pair runs in randomized order with seed 42. One excluded pair plus 20 measured pairs per query. No cache flushing.

| Query | Heap median ms | Indexed median ms | Median reduction | Heap p95 ms | Indexed p95 ms | p95 reduction |
|---|---:|---:|---:|---:|---:|---:|
| players | 177.044 | 132.852 | 25.0% | 186.114 | 144.850 | 22.2% |
| teams | 206.071 | 646.442 | -213.7% | 228.108 | 689.096 | -202.1% |
| filter | 14.493 | 33.192 | -129.0% | 14.845 | 35.255 | -137.5% |
| page | 177.549 | 136.191 | 23.3% | 192.908 | 146.666 | 24.0% |
| match | 0.208 | 0.121 | 41.9% | 0.239 | 0.182 | 24.0% |
| shots | 10.903 | 0.419 | 96.2% | 11.222 | 0.484 | 95.7% |
| season | 1.751 | 1.241 | 29.1% | 2.353 | 1.406 | 40.2% |
| player_filter | 4.828 | 1.351 | 72.0% | 5.121 | 1.463 | 71.4% |

Players and teams rank by goals, 16 rows. Filter searches players for Messi. Page uses player offset 7,500. Match loads the names for match 3869685, shots loads its 30 shot rows, and season retrieves competition 43 / season 106. The player_filter diagnostic selects shots for ID 5503. All other statements come directly from the application. See [sql.json](benchmarks/results/sql.json) and [plans.json](benchmarks/results/plans.json) for SQL, parameters and separate EXPLAIN (ANALYZE, BUFFERS) runs. Plan timings are excluded from the latency samples.

### Plan evidence

| Query | Plan | Shot access | Loops | Plan execution ms |
|---|---|---|---:|---:|
| shots | heap | Seq Scan  | 1 | 11.242 |
| shots | public | Index Scan shots_pkey | 1 | 0.071 |
| player_filter | heap | Seq Scan  | 1 | 4.326 |
| player_filter | public | Bitmap Heap Scan  | 1 | 0.726 |
| teams | heap | Seq Scan  | 1 | 292.954 |
| teams | public | Index Scan shots_player_idx | 113,660 | 834.648 |
| filter | heap | Seq Scan  | 1 | 20.561 |
| filter | public | Seq Scan  | 1 | 48.868 |

### Isolated team ranking optimization

The indexed team plan repeatedly probes shots by player while the heap plan uses a hash join. The indexed name filter also joins shots before narrowing the player set. Selective lookups benefit from indexes, but aggregate rankings can regress.

The [candidate SQL](benchmarks/team.sql) counts home and away fixtures separately from the shot aggregation, retaining zero-shot teams. The original and candidate returned **identical ordered results for 354 teams** on this snapshot. On a fresh indexed copy, the default first 16 rows took **656.07 → 26.70 ms median (95.9% reduction, 24.58×)** and **671.26 → 27.24 ms p95**. One warm-up pair then 20 randomized pairs. See [candidate.json](benchmarks/results/candidate.json). The later backend implementation extends this prototype to all six sorts. See [HTTP results](LEADERBOARD.md).

## Probability algorithm

The production goalDistribution function and an independent recursive enumeration calculate the complete goal-count distribution for one team. Enumeration branches on every miss and goal with shared prefix products, taking O(2ⁿ) time and O(n) stack plus output. Dynamic programming updates n+1 bins in place using O(n²) time and O(n) space. This excludes combining two teams and browser rendering.

Seed 42 generates nested input prefixes. Each implementation warms up while doubling batch size until at least 12 ms. Eleven measured batches alternate order. Times are median batch time per call, with results consumed. Every probability bin and total mass must agree within 1e-10. Raw inputs, calls and times in [dp.json](benchmarks/results/dp.json).

| Shots | Brute force µs | DP µs | Speedup | Max absolute error |
|---:|---:|---:|---:|---:|
| 4 | 0.3344 | 0.0565 | 5.9× | 5.55e-17 |
| 8 | 3.4942 | 0.0949 | 36.8× | 5.55e-17 |
| 12 | 53.2804 | 0.1441 | 369.7× | 3.33e-16 |
| 16 | 862.7266 | 0.2109 | 4,090.8× | 1.47e-15 |
| 20 | 13753.0000 | 0.3099 | 44,383.3× | 4.75e-15 |
| 22 | 54854.4580 | 0.3563 | 153,959.2× | 8.35e-15 |

## Local REST API

One Uvicorn process on 127.0.0.1, local PostgreSQL, HTTPX keep-alive, external data fetches disabled. Three fresh-process launches to first valid summary response took 459.0, 309.7, 324.7 ms (median **324.7 ms**). Includes Python startup, imports and first response. Database and OS caches were not reset. This is process startup, not cloud wake-up time.

Warm runs reuse the last process. Each endpoint and client count has one warm-up wave then three batches of 16 requests. Each client immediately requests the next item when its previous request finishes. Latencies include JSON decoding and client queueing. Throughput divides completed requests by total batch wall time. Non-200 responses, empty payloads, invalid JSON and HTTP exceptions count as errors. See [api.json](benchmarks/results/api.json).

| Route | Clients | Median ms | p95 ms | Requests/s | Error rate |
|---|---:|---:|---:|---:|---:|
| `/competitions` | 1 | 7.97 | 9.83 | 122.18 | 0.00% |
| `/competitions` | 4 | 10.15 | 11.57 | 380.51 | 0.00% |
| `/competitions` | 8 | 14.59 | 23.33 | 432.63 | 0.00% |
| `/competitions/43/seasons/106/matches` | 1 | 10.17 | 10.90 | 91.33 | 0.00% |
| `/competitions/43/seasons/106/matches` | 4 | 28.53 | 36.55 | 132.22 | 0.00% |
| `/competitions/43/seasons/106/matches` | 8 | 53.43 | 68.26 | 134.27 | 0.00% |
| `/matches/3869685/shots` | 1 | 4.43 | 4.90 | 223.12 | 0.00% |
| `/matches/3869685/shots` | 4 | 6.17 | 7.82 | 600.85 | 0.00% |
| `/matches/3869685/shots` | 8 | 10.02 | 17.98 | 595.55 | 0.00% |
| `/matches/3869685/summary` | 1 | 4.00 | 5.47 | 238.06 | 0.00% |
| `/matches/3869685/summary` | 4 | 5.42 | 7.32 | 671.72 | 0.00% |
| `/matches/3869685/summary` | 8 | 9.52 | 17.41 | 650.92 | 0.00% |
| `/players?limit=16` | 1 | 148.49 | 170.79 | 6.75 | 0.00% |
| `/players?limit=16` | 4 | 198.97 | 216.61 | 20.18 | 0.00% |
| `/players?limit=16` | 8 | 281.43 | 935.07 | 17.96 | 0.00% |
| `/teams?limit=16` | 1 | 654.44 | 746.64 | 1.50 | 0.00% |
| `/teams?limit=16` | 4 | 815.56 | 866.12 | 4.88 | 0.00% |
| `/teams?limit=16` | 8 | 1284.01 | 1357.25 | 6.07 | 0.00% |
| `/players/5503/matches?limit=16` | 1 | 16.80 | 25.21 | 55.02 | 0.00% |
| `/players/5503/matches?limit=16` | 4 | 24.07 | 31.05 | 157.86 | 0.00% |
| `/players/5503/matches?limit=16` | 8 | 34.15 | 47.98 | 192.01 | 0.00% |
| `/teams/779/matches?limit=16` | 1 | 8.51 | 10.51 | 115.47 | 0.00% |
| `/teams/779/matches?limit=16` | 4 | 9.83 | 11.82 | 388.09 | 0.00% |
| `/teams/779/matches?limit=16` | 8 | 16.70 | 26.23 | 395.66 | 0.00% |

**1,152 measured warm requests, 0 errors (0.00%).** Rankings perform database-wide aggregations. More concurrency can increase queueing even when throughput rises. These figures do not measure production capacity.

## Tests and coverage

13 Python and 16 JavaScript tests passed, 0 failed. This includes the original 8 Python and 16 JavaScript tests plus 5 Python cases covering catalog fallback, validation, ties, zero shots and team changes. Logs: [python.txt](benchmarks/results/python.txt), [node.txt](benchmarks/results/node.txt), [coverage.json](benchmarks/results/coverage.json).

All eight data routes have functional checks. Catalog and season tests mock the upstream fallback. Summary and shots cover the bundled game and error handling. Both rankings and histories run against PostgreSQL, checking totals, ordering, pagination and invalid IDs. Ingestion tests cover team order, invalid teams and coordinate bounds.

| Python module | Statements | Covered | Coverage |
|---|---:|---:|---:|
| backend/analytics.py | 52 | 51 | 98.1% |
| backend/database.py | 33 | 15 | 45.5% |
| backend/ingest.py | 62 | 19 | 30.6% |
| backend/main.py | 74 | 51 | 68.9% |
| backend/migrate.py | 36 | 0 | 0.0% |
| backend/statsbomb.py | 65 | 57 | 87.7% |
| Total | 322 | 193 | 59.9% |

Node line / branch / function coverage among loaded dist modules: 98.96 / 79.00 / 88.64 percent. This includes data fixtures and excludes unloaded app.js and leaders.js. It is not overall frontend coverage. Tests cover probability math, JSON round trips, coordinate conversion, shootout exclusion and catalog retries. Gaps include browser rendering, production routing, migration and full ingestion orchestration. Benchmark execution is outside test coverage.

## Reproduce

Use a POSIX machine with Python 3.12, curl, Node 24 and the PostgreSQL binaries bundled with pgserver. Run from the repository root with a **local** populated .pgdata cluster. The harness ignores PITCHLAB_DATABASE_URL and PG environment settings, reads the source through a read-only repeatable-read transaction, and creates a private temporary PostgreSQL instance with network listening disabled. The test cluster is shut down and its temporary directory removed on exit.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt pgserver==0.1.4 coverage==7.18.0
unset PITCHLAB_DATABASE_URL
sh backend/local_db.sh start
# Only for a new, empty local cluster. Downloads several GB.
# .venv/bin/python -m backend.ingest
.venv/bin/python benchmarks/fetch.py
.venv/bin/python benchmarks/run.py
.venv/bin/python benchmarks/report.py
.venv/bin/python benchmarks/comparison_report.py
```

Keep baseline commit fa0e98bd available in local Git history. Use a fresh checkout to preserve the recorded outputs. The fetch step caches files under benchmarks/cache. Check SHA-256 values against the saved inputs.json. A full run overwrites results and the report. Individual phases can be requested as arguments to run.py (tests, sql, candidate, api, ingest, dp, verify, compare). Run sql before candidate. This evaluation ran tests and SQL first, then DP, ingestion and API, then candidate on separate copies of the same source.

## Limitations

The full snapshot is local and excluded from Git. Reimporting the changing upstream catalog can change counts and query plans. The replay subset is pinned. The algorithm uses one vector per size. JIT state, scheduling, thermal effects, cache state, connection costs, data skew and planner statistics can affect timings. No CPU pinning, public-network timing, browser load test or production database access. Five replay trials and 20 SQL samples give limited tail precision. These measurements support local comparisons only.


## Potential résumé bullets

Use these only for work you can explain and attribute accurately. The prototype figures below reflect SQL-only measurements. The indexing, worker and algorithm comparisons benchmark existing implementation choices.

- Prototyped a PostgreSQL leaderboard rewrite that reduced median query time **95.9%** (656.07 to 26.70 ms) by aggregating shots and fixtures separately, matching all 354 team records.
- Measured **2.75×** faster ingestion with six Python workers versus sequential processing by replaying 12 matches with 75 ms of simulated HTTP delay per file.
- Verified **96.2% lower median shot lookup latency** (10.90 to 0.42 ms) by comparing indexed and heap schemas over 100,864 shots with EXPLAIN ANALYZE.
- Validated a dynamic program against all **4,194,304 binary outcomes** for 22 shots, measuring 0.356 µs per distribution versus 54.85 ms for enumeration, with maximum absolute bin error 8.4e-15 across six sizes.
- Measured **672 requests/s at 7.32 ms p95** on the local match-summary route using four clients in a 1,152-request test spanning 8 endpoints and three concurrency levels.
- Extended automated tests from **24 to 29** by adding catalog fallback and validation cases, covering all eight data endpoints with functional checks.
