"""Resume from committed match IDs. Keep only a few event files in memory."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx
from psycopg.types.json import Jsonb

from backend import database, statsbomb


def download(client, path):
    for attempt in range(4):
        try:
            response = client.get(path)
            response.raise_for_status()
            rows = response.json()
            if not isinstance(rows, list) or not rows:
                raise ValueError(f"Empty or invalid response for {path}")
            return rows
        except (httpx.HTTPError, ValueError) as exc:
            if attempt == 3 or (isinstance(exc, httpx.HTTPStatusError)
                                and exc.response.status_code == 404):
                raise
            time.sleep(2 ** attempt)


def import_match(client, fixture):
    mid = fixture["match_id"]
    game = statsbomb.parse_events(download(client, f"events/{mid}.json"), True)
    ids = [fixture[k][k + "_id"] for k in ("home_team", "away_team")]
    if game["team_ids"] == ids[::-1]:
        game["teams"].reverse()
        game["team_ids"].reverse()
        for shot in game["shots"]:
            shot["team"] = "away" if shot["team"] == "home" else "home"
    if game["team_ids"] != ids:
        raise ValueError("Fixture and event teams disagree")
    database.save(mid, game)


def run():
    database.initialize()
    errors = 0
    fixtures = {}
    with httpx.Client(base_url=statsbomb.BASE + "/", timeout=45) as client, ThreadPoolExecutor(6) as pool:
        seasons = {(c["competition_id"], c["season_id"]) for c in download(client, "competitions.json")}
        jobs = {pool.submit(download, client, f"matches/{c}/{s}.json"): (c,s) for c,s in seasons}
        for job in as_completed(jobs):
            try:
                for row in job.result():
                    fixtures[row["match_id"]] = row
            except Exception as exc:
                errors += 1
                print("Failed season", jobs[job], str(exc))
        with database.connect() as db:
            db.cursor().executemany("""INSERT INTO fixtures VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (match_id) DO UPDATE SET metadata=excluded.metadata,
                played_on=excluded.played_on, competition_id=excluded.competition_id,
                season_id=excluded.season_id""",
                [(mid, f["competition"]["competition_id"], f["season"]["season_id"],
                  f["match_date"], Jsonb(f)) for mid,f in fixtures.items()])
            saved = {r["id"] for r in db.execute("SELECT id FROM matches")}
        pending = sorted(fixtures.keys() - saved)
        print(len(seasons), "seasons,", len(fixtures), "fixtures,", len(pending), "pending")
        jobs = {pool.submit(import_match, client, fixtures[mid]): mid for mid in pending}
        for n, job in enumerate(as_completed(jobs), 1):
            try:
                job.result()
            except Exception as exc:
                errors += 1
                print("Failed match", jobs[job], str(exc), repr(exc.__cause__))
            if n % 250 == 0:
                print(n, "processed;", errors, "errors")
    print("Finished;", errors, "errors")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(run())
