import json
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

import psycopg
from backend import analytics, database, statsbomb

app = FastAPI(title="PitchLab API")
app.include_router(analytics.router)


def load_match():
    # The frontend snapshot wraps a JSON object in a JavaScript export.
    path = Path(__file__).resolve().parents[1] / "dist" / "match-data.js"
    source = path.read_text(encoding="utf-8")
    payload = source.split("export const matchData = ", 1)[1]
    return json.loads(payload.strip().removesuffix(";"))


match = load_match()


def find_match(match_id: int):
    if database.enabled():
        try:
            stored = database.read(match_id)
            if stored is not None:
                return stored
            game = statsbomb.load_events(match_id, with_ids=True)
            database.save(match_id, game)
            return game
        except psycopg.Error as exc:
            if match_id != match["matchId"]:
                raise HTTPException(503, "Match database unavailable") from exc
        except HTTPException:
            if match_id != match["matchId"]:
                raise
    if match_id == match["matchId"]:
        return match
    return statsbomb.load_events(match_id)


@app.get("/competitions")
def competitions():
    """One record per available competition and season."""
    if database.enabled():
        with database.connect() as db:
            rows = db.execute("""SELECT DISTINCT competition_id, season_id,
                metadata->'competition'->>'competition_name' AS competition_name,
                metadata->'competition'->>'country_name' AS country_name,
                metadata->'home_team'->>'home_team_gender' AS competition_gender,
                metadata->'season'->>'season_name' AS season_name
                FROM fixtures JOIN matches ON matches.id=fixtures.match_id""").fetchall()
            if rows:
                return rows
    return statsbomb.fetch("competitions.json")


@app.get("/competitions/{competition_id}/seasons/{season_id}/matches")
def matches(competition_id: int, season_id: int):
    """Use match_id from a result to request its shots or summary."""
    if database.enabled():
        with database.connect() as db:
            rows = db.execute("""SELECT metadata FROM fixtures JOIN matches ON matches.id=fixtures.match_id
                WHERE competition_id=%s AND season_id=%s""", (competition_id, season_id)).fetchall()
            if rows:
                return [r["metadata"] for r in rows]
    return statsbomb.fetch(f"matches/{competition_id}/{season_id}.json")


@app.get("/matches/{match_id}/summary")
def get_summary(match_id: int):
    game = find_match(match_id)
    summary = {"match_id": match_id}
    for side, name in zip(("home", "away"), game["teams"]):
        shots = [shot for shot in game["shots"] if shot["team"] == side]
        summary[f"{side}_team"] = name
        summary[f"{side}_goals"] = sum(shot["goal"] for shot in shots)
        summary[f"{side}_xg"] = round(sum(shot["xg"] for shot in shots), 2)
    return summary


@app.get("/matches/{match_id}/shots")
def get_shots(match_id: int, team: Literal["home", "away"] | None = None):
    match = find_match(match_id)

    shots = match["shots"]
    if team is not None:
        shots = [shot for shot in shots if shot["team"] == team]

    return {
        **{key: match[key] for key in ("competition", "date") if key in match},
        "match_id": match_id,
        "teams": match["teams"],
        "count": len(shots),
        "shots": shots,
    }


DIST = Path(__file__).resolve().parents[1] / "dist"


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
@app.get("/index.html", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    html = (DIST / "index.html").read_text(encoding="utf-8")
    return html.replace("<body>", '<body data-api="true">')


# Keep static asset routing after all API routes.
app.mount("/", StaticFiles(directory=DIST), name="dashboard")
