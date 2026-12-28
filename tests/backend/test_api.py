import unittest
from unittest.mock import patch

import httpx
from backend import statsbomb

from fastapi.testclient import TestClient

from backend.main import app


class ShotTests(unittest.TestCase):
    def setUp(self):
        disabled = patch("backend.database.enabled", return_value=False)
        disabled.start()
        self.addCleanup(disabled.stop)
        statsbomb.load_events.cache_clear()
        self.addCleanup(statsbomb.load_events.cache_clear)
        mock = patch("backend.statsbomb.httpx.get", return_value=httpx.Response(404))
        self.get = mock.start()
        self.addCleanup(mock.stop)

    def test_summary(self):
        with TestClient(app) as client:
            response = client.get("/matches/3869685/summary")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json(), {
                "match_id": 3869685,
                "home_team": "Argentina", "away_team": "France",
                "home_goals": 3, "away_goals": 3,
                "home_xg": 2.76, "away_xg": 2.27,
            })
            self.assertEqual(client.get("/matches/1/summary").status_code, 404)
            self.assertEqual(client.get("/matches/abc/summary").status_code, 422)

    def test_shots(self):
        with TestClient(app) as client:
            path = "/matches/3869685/shots"
            away = client.get(path, params={"team": "away"}).json()
            self.assertEqual(away["count"], 10)
            self.assertTrue(all(s["team"] == "away" for s in away["shots"]))
            self.assertEqual(client.get(path).json()["count"], 30)
            self.assertEqual(client.get(path + "?team=other").status_code, 422)
            self.assertEqual(client.get("/matches/1/shots").status_code, 404)

    def test_remote_match(self):
        home, away = {"name": "Spain"}, {"name": "England"}
        shot = {
            "type": {"name": "Shot"}, "team": away, "period": 4,
            "location": [96, 40], "minute": 117, "player": {"name": "Player"},
            "shot": {"statsbomb_xg": 0.42, "body_part": {"name": "Head"},
                     "outcome": {"name": "Goal"}},
        }
        events = [{"type": {"name": "Starting XI"}, "team": t} for t in (home, away)]
        events.extend([shot, dict(shot, period=5)])
        self.get.return_value = httpx.Response(200, json=events, request=httpx.Request("GET", statsbomb.BASE))
        with TestClient(app) as client:
            path = "/matches/3943043"
            result = client.get(path + "/shots?team=away").json()
            self.assertEqual(result["count"], 1)
            self.assertEqual(result["shots"][0]["x"], 84)
            self.assertEqual(result["shots"][0]["y"], 34)
            summary = client.get(path + "/summary").json()
            self.assertEqual(summary["away_goals"], 1)
            self.assertEqual(summary["away_xg"], 0.42)
            self.get.assert_called_once()

    def test_upstream_errors_are_not_cached(self):
        self.get.side_effect = [
            httpx.ReadTimeout("timeout"),
            httpx.Response(200, json=[], request=httpx.Request("GET", statsbomb.BASE)),
        ]
        with TestClient(app) as client:
            self.assertEqual(client.get("/matches/2/shots").status_code, 504)
            self.assertEqual(client.get("/matches/2/shots").status_code, 502)
