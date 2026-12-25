"""Regenerate BENCHMARKS.md from raw measurements using only the standard library."""
from pathlib import Path
from statistics import median
import math
import re
import json

root=Path(__file__).resolve().parents[1]
out=root/'benchmarks/results'
def read(name):
    return json.loads((out/(name+'.json')).read_text())

def stats(xs):
    xs=sorted(xs)
    return median(xs),xs[math.ceil(.95*len(xs))-1]

def pct(a,b):
    return 100*(1-b/a)

def link(name):
    return f'[{name}](benchmarks/results/{name})'

lines=[]
add=lines.append
env=read("environment")
rows=env['rows']
add(f"""# PitchLab performance evaluation

Baseline application revision `fa0e98bd`. The SQL and API tables below document the original workload. The test counts cover the updated backend. See the [integrated leaderboard report](LEADERBOARD.md) for current latency and correctness results. Local snapshot only. All times below are measured wall time. A positive reduction means faster. Ratios divide the baseline median by the comparison median. Percentiles use nearest rank and medians average the middle pair for even counts.

## Scope and environment

The JavaScript dashboard computes shot probabilities locally. Vercel proxies data requests to FastAPI. Psycopg opens connections to PostgreSQL for queries and match storage. A Python worker pool imports StatsBomb fixtures. Tests below use local Uvicorn and a disposable database. No deployed services were load-tested.

- {env.get('cpu',env['platform'])}, {env['cpu_count']} logical CPUs, {int(env.get('ram',0))/2**30:g} GiB RAM, {env['platform']}.
- Python {env['python']}, Node {env['node']}, {env['postgres'].split(' on ')[0]}. Versions and server configuration in {link('environment.json')}.
- {len(rows)} PostgreSQL tables, {env['competitions']} competitions, {env['season_pairs']} competition-season pairs and {len(env['routes'])} data routes from OpenAPI. Static files, docs and HTML aliases are excluded.

| Table | Verified rows |
|---|---:|""")
for k,v in rows.items():add(f'| {k} | {v:,} |')
add("""
## Ingestion

12 fixed matches from the 2022 World Cup, selected by the largest match IDs at the pinned revision. The timed region covers thread creation, reading raw JSON, parsing, validation, normalization and per-match transactional writes through the real importer. Each run starts with empty tables in a dedicated schema. The clock excludes catalog discovery, fixture metadata upserts, initial download, truncation and result checks. The serial path calls the same function directly. All runs verify the match count and identical ordered shot rows.

Memory mode wraps cached bytes in HTTPX responses. HTTP mode serves the same bytes on loopback with a **synthetic 75 ms wait per file** before transfer. This measures latency hiding under controlled conditions, not public internet performance. Seed 42 shuffles worker counts each round. One warm-up round per mode and five measured rounds. Rates use the median run duration. Raw seconds and rates for every run, including warm-up rep 0, are in """+link("ingest.json")+" and file hashes in "+link("inputs.json")+""".

| Mode | Workers | Median s | Matches/s | Shots/s | Reduction | Speedup |
|---|---:|---:|---:|---:|---:|---:|""")
ing=read('ingest')
assert len(ing)==48
chart=[]
for mode in ['memory','http75']:
    for n in [1,2,4,6]:
        samples=[x for x in ing if x['mode']==mode and x['workers']==n and x['rep']]
        assert len(samples)==5
        t=median(x['seconds'] for x in samples)
        if n==1: base=t
        chart.append((mode,n,t))
        add(f"| {mode} | {n} | {t:.4f} | {samples[0]['matches']/t:.2f} | {samples[0]['shots']/t:.1f} | {pct(base,t):.1f}% | {base/t:.2f}× |")
add(f"\nMedian elapsed seconds for {ing[0]['matches']} matches and {ing[0]['shots']} shots per run. Shorter is better.\n\n```text")
for mode,n,t in chart:
    add(f"{mode:7} {n} worker(s) {'█'*round(36*t/max(x[2] for x in chart))} {t:.3f}")
add("```")
for mode in ['memory','http75']:
    best=min((t,n) for m,n,t in chart if m==mode)
    add(f"\nFastest observed {mode} median was {best[0]:.4f} s with {best[1]} worker(s).")

add("""
## PostgreSQL

The indexed side is a fresh copy using backend/schema.sql. The control uses CREATE TABLE AS copies without indexes **or constraints**. No indexes are removed. Primary keys, uniqueness and foreign-key information can influence planning, so these are schema comparisons. Both sides were analyzed and queried over the same open Unix-socket connection with automatic prepared statements off. Output rows were compared before timing. Timing includes planning, execution, transfer and Psycopg decoding, excluding connection setup. Each pair runs in randomized order with seed 42. One excluded pair plus 20 measured pairs per query. No cache flushing.

| Query | Heap median ms | Indexed median ms | Median reduction | Heap p95 ms | Indexed p95 ms | p95 reduction |
|---|---:|---:|---:|---:|---:|---:|""")
sql=read("sql")
plans=read("plans")
for name in plans:
    a,b=[stats(x['ms'] for x in sql if x['query']==name and x['rep'] and x['indexed']==side) for side in [False,True]]
    add(f"| {name} | {a[0]:.3f} | {b[0]:.3f} | {pct(a[0],b[0]):.1f}% | {a[1]:.3f} | {b[1]:.3f} | {pct(a[1],b[1]):.1f}% |")
add(f"""
Players and teams rank by goals, 16 rows. Filter searches players for Messi. Page uses player offset 7,500. Match loads the names for match 3869685, shots loads its 30 shot rows, and season retrieves competition 43 / season 106. The player_filter diagnostic selects shots for ID 5503. All other statements come directly from the application. See {link('sql.json')} and {link('plans.json')} for SQL, parameters and separate EXPLAIN (ANALYZE, BUFFERS) runs. Plan timings are excluded from the latency samples.

### Plan evidence

| Query | Plan | Shot access | Loops | Plan execution ms |
|---|---|---|---:|---:|""")
def walk(p):
    yield p
    for child in p.get("Plans",[]): yield from walk(child)
for name in ['shots','player_filter','teams','filter']:
    for side in ['heap','public']:
        plan=plans[name][side]
        for p in walk(plan['Plan']):
            if p.get('Relation Name')=='shots':
                add(f"| {name} | {side} | {p['Node Type']} {p.get('Index Name','')} | {p['Actual Loops']:,} | {plan['Execution Time']:.3f} |")
c=read("candidate")
a,b=[stats(x['ms'] for x in c['timings'] if x['key']==key and x['rep']) for key in ['baseline','candidate']]
add(f"""
### Isolated team ranking optimization

The indexed team plan repeatedly probes shots by player while the heap plan uses a hash join. The indexed name filter also joins shots before narrowing the player set. Selective lookups benefit from indexes, but aggregate rankings can regress.

The [candidate SQL](benchmarks/team.sql) counts home and away fixtures separately from the shot aggregation, retaining zero-shot teams. The original and candidate returned **identical ordered results for {c['all_equal']} teams** on this snapshot. On a fresh indexed copy, the default first 16 rows took **{a[0]:.2f} → {b[0]:.2f} ms median ({pct(a[0],b[0]):.1f}% reduction, {a[0]/b[0]:.2f}×)** and **{a[1]:.2f} → {b[1]:.2f} ms p95**. One warm-up pair then 20 randomized pairs. See {link('candidate.json')}. The later backend implementation extends this prototype to all six sorts. See [HTTP results](LEADERBOARD.md).

## Probability algorithm

The production goalDistribution function and an independent recursive enumeration calculate the complete goal-count distribution for one team. Enumeration branches on every miss and goal with shared prefix products, taking O(2ⁿ) time and O(n) stack plus output. Dynamic programming updates n+1 bins in place using O(n²) time and O(n) space. This excludes combining two teams and browser rendering.

Seed 42 generates nested input prefixes. Each implementation warms up while doubling batch size until at least 12 ms. Eleven measured batches alternate order. Times are median batch time per call, with results consumed. Every probability bin and total mass must agree within 1e-10. Raw inputs, calls and times in {link('dp.json')}.

| Shots | Brute force µs | DP µs | Speedup | Max absolute error |
|---:|---:|---:|---:|---:|""")
dp=read('dp')['rows']
for n in sorted(set(x['n'] for x in dp)):
    group=[x for x in dp if x['n']==n]
    a,b=[1000*median(x['ms'] for x in group if x['algorithm']==key) for key in ['brute','dp']]
    add(f"| {n} | {a:.4f} | {b:.4f} | {a/b:,.1f}× | {group[0]['error']:.3g} |")
api=read('api')
cold=[x['ms'] for x in api['cold']]
add(f"""
## Local REST API

One Uvicorn process on 127.0.0.1, local PostgreSQL, HTTPX keep-alive, external data fetches disabled. Three fresh-process launches to first valid summary response took {', '.join(f'{x:.1f}' for x in cold)} ms (median **{median(cold):.1f} ms**). Includes Python startup, imports and first response. Database and OS caches were not reset. This is process startup, not cloud wake-up time.

Warm runs reuse the last process. Each endpoint and client count has one warm-up wave then three batches of 16 requests. Each client immediately requests the next item when its previous request finishes. Latencies include JSON decoding and client queueing. Throughput divides completed requests by total batch wall time. Non-200 responses, empty payloads, invalid JSON and HTTP exceptions count as errors. See {link('api.json')}.

| Route | Clients | Median ms | p95 ms | Requests/s | Error rate |
|---|---:|---:|---:|---:|---:|""")
paths=list(dict.fromkeys(x['path'] for x in api['warm']))
assert len(paths)==len(env['routes'])
errors=total=0
for path in paths:
    for level in (1,4,8):
        batches=[x for x in api['warm'] if x['path']==path and x['level']==level]
        obs=sum([x['observations'] for x in batches],[])
        assert len(obs)==48
        med,tail=stats(o['ms'] for o in obs)
        bad=sum(o['status']!=200 for o in obs)
        total+=len(obs)
        errors+=bad
        rate=len(obs)/sum(x['seconds'] for x in batches)
        add(f"| `{path}` | {level} | {med:.2f} | {tail:.2f} | {rate:.2f} | {100*bad/len(obs):.2f}% |")
cov=read('coverage')
pylog=(out/'python.txt').read_text()
jslog=(out/'node.txt').read_text()
pycount=int(re.search(r'Ran (\d+) tests',pylog)[1])
jscount=int(re.search(r'pass (\d+)',jslog)[1])
assert pylog.strip().endswith('OK') and "fail 0" in jslog
add(f"""
**{total:,} measured warm requests, {errors} errors ({100*errors/total:.2f}%).** Rankings perform database-wide aggregations. More concurrency can increase queueing even when throughput rises. These figures do not measure production capacity.

## Tests and coverage

{pycount} Python and {jscount} JavaScript tests passed, 0 failed. This includes the original 8 Python and 16 JavaScript tests plus 5 Python cases covering catalog fallback, validation, ties, zero shots and team changes. Logs: {link('python.txt')}, {link('node.txt')}, {link('coverage.json')}.

All eight data routes have functional checks. Catalog and season tests mock the upstream fallback. Summary and shots cover the bundled game and error handling. Both rankings and histories run against PostgreSQL, checking totals, ordering, pagination and invalid IDs. Ingestion tests cover team order, invalid teams and coordinate bounds.

| Python module | Statements | Covered | Coverage |
|---|---:|---:|---:|""")
for f,v in list(cov['files'].items())+[('Total',cov)]:
    s=v['totals' if f=='Total' else 'summary']
    add(f"| {f} | {s['num_statements']} | {s['covered_lines']} | {s['percent_covered']:.1f}% |")
nodepct = ' / '.join(re.findall(r'[0-9.]+', next(line for line in jslog.splitlines() if 'all files' in line)))
add(f"""
Node line / branch / function coverage among loaded dist modules: {nodepct} percent. This includes data fixtures and excludes unloaded app.js and leaders.js. It is not overall frontend coverage. Tests cover probability math, JSON round trips, coordinate conversion, shootout exclusion and catalog retries. Gaps include browser rendering, production routing, migration and full ingestion orchestration. Benchmark execution is outside test coverage.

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
""")
def mid(name,indexed):
    return median(x['ms'] for x in sql if x['rep'] and x['indexed']==indexed and x['query']==name)

def warm(path,level):
    return [o for x in api['warm'] if x['level']==level and x['path']==path for o in x['observations']]

def elapsed(mode,n):
    return next(t for m,w,t in chart if m==mode and w==n)

serial,parallel=elapsed('http75',1),elapsed('http75',6)
lookup,idx=mid('shots',False),mid('shots',True)
t0,t1=[median(x['ms'] for x in c['timings'] if x['rep'] and x['key']==k) for k in ['baseline','candidate']]
d0,d1=[median(x['ms'] for x in dp if x['n']==22 and x['algorithm']==k) for k in ['brute','dp']]
maxerr=max(x['error'] for x in dp)
summary="/matches/3869685/summary"
med4,p954=stats(o['ms'] for o in warm(summary,4))
rps4=len(warm(summary,4))/sum(x['seconds'] for x in api['warm'] if x['path']==summary and x['level']==4)
overview=f"""
## Findings

- The main bottleneck was team rankings. At one client the warm API median was {median(o['ms'] for o in warm('/teams?limit=16',1)):.1f} ms. An initial SQL prototype reduced the query median by {pct(t0,t1):.1f}% while preserving the full default leaderboard. The [follow-up](LEADERBOARD.md) covers all sorts, search and pagination.
- Six workers brought the delayed replay down from {serial:.3f} to {parallel:.3f} s. With memory inputs the six-worker gain was only {pct(elapsed('memory',1),elapsed('memory',6)):.1f}%. Benchmark with representative latency before tuning worker count.
- The indexed schema cut the median single-match shot query by {pct(lookup,idx):.1f}% but regressed team rankings and name search. Inspect plans by workload.
- All {total:,} warm HTTP requests completed with {errors} errors. The test suite passed {pycount+jscount} cases.

"""
lines[0]=lines[0].replace('## Scope and environment',overview+'## Scope and environment')
add(f"""
## Potential résumé bullets

Use these only for work you can explain and attribute accurately. The prototype figures below reflect SQL-only measurements. The indexing, worker and algorithm comparisons benchmark existing implementation choices.

- Prototyped a PostgreSQL leaderboard rewrite that reduced median query time **{pct(t0,t1):.1f}%** ({t0:.2f} to {t1:.2f} ms) by aggregating shots and fixtures separately, matching all {c['all_equal']} team records.
- Measured **{serial/parallel:.2f}×** faster ingestion with six Python workers versus sequential processing by replaying {ing[0]['matches']} matches with 75 ms of simulated HTTP delay per file.
- Verified **{pct(lookup,idx):.1f}% lower median shot lookup latency** ({lookup:.2f} to {idx:.2f} ms) by comparing indexed and heap schemas over {rows['shots']:,} shots with EXPLAIN ANALYZE.
- Validated a dynamic program against all **{2**22:,} binary outcomes** for 22 shots, measuring {d1*1000:.3f} µs per distribution versus {d0:.2f} ms for enumeration, with maximum absolute bin error {maxerr:.2g} across six sizes.
- Measured **{rps4:.0f} requests/s at {p954:.2f} ms p95** on the local match-summary route using four clients in a {total:,}-request test spanning {len(paths)} endpoints and three concurrency levels.
- Extended automated tests from **24 to {pycount+jscount}** by adding catalog fallback and validation cases, covering all eight data endpoints with functional checks.
""")
(root/'BENCHMARKS.md').write_text('\n'.join(lines))
