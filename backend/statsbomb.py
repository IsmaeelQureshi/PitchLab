"""Read public StatsBomb data on demand. Cache only normalized matches."""
from functools import lru_cache

import httpx
from fastapi import HTTPException

BASE = "https://raw.githubusercontent.com/hudl/open-data/master/data"


def fetch(path):
    try:
        response = httpx.get(f"{BASE}/{path}", timeout=20)
        if response.status_code == 404:
            raise HTTPException(404, "StatsBomb resource not found")
        response.raise_for_status()
        records = response.json()
        if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
            raise ValueError
        return records
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "StatsBomb request timed out") from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(502, "Unable to read StatsBomb data") from exc


def normalize(events):
    # StatsBomb Starting XI events are ordered home, away.
    teams = [e["team"]["name"] for e in events if e["type"]["name"] == "Starting XI"]
    if len(teams) != 2 or len(set(teams)) != 2:
        raise ValueError("Missing starting lineups")
    shots = []
    for event in events:
        if event["type"]["name"] != "Shot" or event["period"] not in (1, 2, 3, 4):
            continue
        shot = event["shot"]
        x, y = event["location"][:2]
        # Some near-corner shots are recorded up to 0.5 units past the end line.
        if 120 < x <= 120.5:
            x = 120
        xg = shot["statsbomb_xg"]
        if not (0 <= x <= 120 and 0 <= y <= 80 and 0 <= xg <= 1):
            raise ValueError("Invalid shot")
        part = shot["body_part"]["name"]
        shots.append({
            "id": len(shots) + 1,
            "team": ("home", "away")[teams.index(event["team"]["name"])],
            "player": event["player"]["name"],
            "minute": event["minute"],
            "x": x * 105 / 120,
            "y": y * 68 / 80,
            "xg": xg,
            "bodyPart": {"Head": "head", "Left Foot": "foot", "Right Foot": "foot"}.get(part, "other"),
            "goal": shot["outcome"]["name"] == "Goal",
        })
    return {"teams": teams, "shots": shots}


@lru_cache(maxsize=128)
def load_events(match_id, with_ids=False):
    return parse_events(fetch(f"events/{match_id}.json"), with_ids)


def parse_events(events, with_ids=False):
    try:
        game = normalize(events)
        if with_ids:
            teams = [e["team"]["id"] for e in events if e["type"]["name"] == "Starting XI"]
            players = {}
            shooters = []
            for event in events:
                if event.get("period") not in (1, 2, 3, 4):
                    continue
                team = event["team"]["id"]
                if team not in teams:
                    raise ValueError("Unknown team")
                participants = [p["player"] for p in event.get("tactics", {}).get("lineup", [])]
                if "player" in event:
                    participants.append(event["player"])
                if "substitution" in event:
                    participants.append(event["substitution"]["replacement"])
                for player in participants:
                    players[player["id"]] = (player["name"], team)
                if event["type"]["name"] == "Shot":
                    shooters.append(event["player"]["id"])
            game.update(team_ids=teams, players=players, shooters=shooters)
        return game
    except (KeyError, ValueError, TypeError, IndexError) as exc:
        raise HTTPException(502, "Invalid StatsBomb event data") from exc
