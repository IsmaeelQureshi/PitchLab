"""Generate the integrated route measurements without replacing historical data."""
import json
import math
from statistics import median
from pathlib import Path

root = Path(__file__).resolve().parents[1]
out = root / 'benchmarks/results'


def read(name):
    return json.loads((out / (name+'.json')).read_text())


def metrics(run,path,level):
    trials=[b for b in read('api_'+run)['warm'] if b['path']==path and b['level']==level]
    obs=[o for b in trials for o in b['observations']]
    assert len(obs)==48
    times=sorted(o['ms'] for o in obs)
    return (median(times), times[math.ceil(.95*len(times))-1],
            len(times)/sum(b['seconds'] for b in trials),sum(o['status']!=200 for o in obs))


def render():
    data=read('equivalence')
    path='/teams?limit=16'
    lines=[f"""# Integrated team leaderboard

The [backend](backend/analytics.py) counts home and away fixtures separately, groups shots by team, then joins those totals to the teams that played. It retains teams with no shots, preserves null rates, and uses unrounded rates and xG for ordering. Player rankings and match histories retain their existing SQL.

## Local HTTP comparison

Default first 16 teams, ordered by goals. Baseline query from `{data['base'][:8]}`, followed by the integrated route on the same disposable PostgreSQL copy. Each variant used a fresh Uvicorn process, one warm-up wave per client count, and three batches of 16 requests at each level. Timings include HTTP, database access, serialization and response decoding. P95 uses nearest rank. No cloud traffic. Fixed execution order and local cache state can affect the comparison.

| Clients | Median before → after (ms) | Reduction | p95 before → after (ms) | Reduction | Requests/s before → after | Errors before / after |
|---:|---:|---:|---:|---:|---:|---:|"""]
    for level in (1,4,8):
        a,b=[metrics(run,path,level) for run in ('before','after')]
        lines.append(f"| {level} | {a[0]:.2f} → {b[0]:.2f} | {100*(1-b[0]/a[0]):.1f}% | {a[1]:.2f} → {b[1]:.2f} | {100*(1-b[1]/a[1]):.1f}% | {a[2]:.2f} → {b[2]:.2f} | {a[3]} / {b[3]} |")
    paths=list(dict.fromkeys(b['path'] for b in read('api_after')['warm']))
    assert len(paths)==8
    lines.append(f"""
## Correctness

Compared all {data['teams']} team rows field by field and in order for each of the six sort keys. All {len(data['cases'])} API comparisons against filtered slices of the original rankings passed. The matrix combines six sorts, 11 search inputs (empty, whitespace, partial, mixed case, Unicode, punctuation and absent names) and six pagination scenarios, including past the last row. This exercises representative inputs, not every possible string. Filtered and paginated requests were checked for correctness. The speedup above applies to the default page only.

## Updated API measurements

Each cell lists median ms / p95 ms / requests per second for 48 measured requests.

| Route | 1 client | 4 clients | 8 clients | Errors |
|---|---:|---:|---:|---:|""")
    for name in paths:
        cells=[metrics('after',name,n) for n in (1,4,8)]
        lines.append(f"| `{name}` | " + " | ".join(f"{m:.2f} / {p:.2f} / {r:.2f}" for m,p,r,e in cells) + f" | {sum(c[3] for c in cells)} |")
    cold=[r['ms'] for r in read('api_after')['cold']]
    lines.append(f"""
Three fresh-process launches to the first match summary response had median latency {median(cold):.2f} ms. Baseline startup includes benchmark code injection, so it is excluded from the speedup calculation.

[Baseline HTTP](benchmarks/results/api_before.json) • [Updated HTTP](benchmarks/results/api_after.json) • [Equivalence cases](benchmarks/results/equivalence.json) • [Original plan](benchmarks/results/plan_before.json) • [New plan](benchmarks/results/plan_after.json)

## Reproduce

Follow the [environment setup](BENCHMARKS.md#reproduce) with local PostgreSQL populated. The local Git history must contain the baseline commit. Run from the project root.

```sh
.venv/bin/python benchmarks/run.py verify compare tests
.venv/bin/python benchmarks/comparison_report.py
```
""")
    (root/'LEADERBOARD.md').write_text('\n'.join(lines))


if __name__=='__main__':
    render()
