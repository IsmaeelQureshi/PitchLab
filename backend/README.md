# Local match API

Run from the repository root using Python 3.12 and a virtual environment.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m pip install pgserver==0.1.4
sh backend/local_db.sh start
.venv/bin/python -m backend.database
.venv/bin/python -m uvicorn backend.main:app --reload --reload-dir backend
```

Open http://127.0.0.1:8000/ for the dashboard and http://127.0.0.1:8000/docs for the API. Use Players or Teams to search and sort, then select a name and a fixture. Request /matches/3943043/summary or /matches/3943043/shots.
The first request stores the match, participants and shots. Subsequent requests use PostgreSQL.
Competition and fixture lists use stored fixtures when available and fall back to StatsBomb for empty results. Goals count shot events only,
excluding shootouts and own goals recorded as separate events.

The helper uses the postgres database in a dedicated cluster under .pgdata with a private
Unix socket. Stop it with `sh backend/local_db.sh stop`. Restart with the start command.
For an existing PostgreSQL database skip pgserver and the helper, set PITCHLAB_DATABASE_URL
to a dedicated database connection string in your shell before initializing and starting the API.
Without a local cluster or URL the API uses the in-memory fallback.

Run offline API tests with `.venv/bin/python -m unittest discover -s tests/backend -p test_api.py`.

## Player and team analytics

Search stored matches with `GET /players?q=messi` or `GET /teams?q=argentina`.
Use the returned ID in `/players/5503/matches` or `/teams/779/matches` to see
each fixture and opponent in descending date order. These endpoints require PostgreSQL.

Rank by `sort=goals` (default), `shots`, `matches`, `xg`, `xg_per_shot` or
`conversion_pct`. Use `limit` (1–100, default 25) and `offset` (default 0) on all four routes.
Conversion is goals divided by shots as a percentage. Rates are null for zero shots.
Totals use unrounded shot values. Only imported matches count toward the rankings.

Run the read-only PostgreSQL checks with `.venv/bin/python -m unittest discover -s tests/backend -p test_analytics.py`.

## Bulk import

With PostgreSQL running, run the following from the project root.

```sh
.venv/bin/python -u -m backend.ingest
```

This refreshes fixture metadata and downloads events for missing match IDs with
six workers. Allow several GB of network traffic. Each match commits separately.
Rerun the command after interruptions or failures. Failed seasons and matches are
printed and the command exits nonzero on failure. Existing match events are skipped,
so upstream corrections to previously imported shots are not applied automatically.

The fixtures table stores match dates, competition and season IDs, and the original
fixture metadata. The normalized tables keep teams, participants and shots from
periods 1–4. Full event files are discarded after processing.
Check outstanding fixture IDs in PostgreSQL with

```sql
SELECT f.match_id FROM fixtures f
LEFT JOIN matches m ON m.id = f.match_id WHERE m.id IS NULL;
```
