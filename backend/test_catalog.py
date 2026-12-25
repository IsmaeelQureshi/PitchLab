import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend.main import app
from backend import database, statsbomb


class CatalogTests(unittest.TestCase):
    def test_catalog_and_season_fallback(self):
        with patch.object(database, "enabled", return_value=False), \
             patch.object(statsbomb, "fetch", side_effect=[[{"competition_id": 43}], [{"match_id": 1}]]) as fetch, \
             TestClient(app) as client:
            self.assertEqual(client.get("/competitions").json(), [{"competition_id": 43}])
            self.assertEqual(client.get("/competitions/43/seasons/106/matches").json(), [{"match_id": 1}])
            fetch.assert_called_with("matches/43/106.json")
            self.assertEqual(client.get("/competitions/43/seasons/bad/matches").status_code, 422)
            self.assertEqual(fetch.call_count, 2)

    def test_rankings_require_database(self):
        with patch.object(database, "enabled", return_value=False), TestClient(app) as client:
            for kind in ("teams", "players"):
                self.assertEqual(client.get("/" + kind).status_code, 503)
                self.assertEqual(client.get("/" + kind + "?limit=101").status_code, 422)
