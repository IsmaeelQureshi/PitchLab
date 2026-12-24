import unittest
from typing import get_args

from fastapi.testclient import TestClient

from backend import database
from backend.analytics import Sort
from backend.main import app


@unittest.skipUnless(database.enabled(), "requires a configured PostgreSQL database")
class AnalyticsTests(unittest.TestCase):
    def test_rankings_and_history(self):
        with database.connect() as db:
            totals = db.execute("SELECT count(*) AS shots, count(*) FILTER (WHERE goal) AS goals FROM shots").fetchone()
        with TestClient(app) as client:
            for kind in ("players", "teams"):
                path = "/" + kind
                rows = []
                while True:
                    page = client.get(path, params={"offset": len(rows), "limit": 100}).json()
                    rows.extend(page)
                    if len(page) < 100:
                        break
                self.assertEqual(len(rows), len({row["id"] for row in rows}))
                for field in ("shots", "goals"):
                    self.assertEqual(sum(row[field] for row in rows), totals[field])
                for row in rows:
                    if not row["shots"]:
                        self.assertIsNone(row["conversion_pct"])
                        self.assertIsNone(row["xg_per_shot"])
                for metric in get_args(Sort):
                    result = client.get(path, params={"sort": metric})
                    self.assertEqual(result.status_code, 200)
                    values = [r[metric] for r in result.json() if r[metric] is not None]
                    self.assertEqual(values, sorted(values, reverse=True))
                self.assertEqual(client.get(path + "?sort=invalid").status_code, 422)
                self.assertEqual(client.get(path + "/-1/matches").status_code, 404)
                if rows:
                    leader = rows[0]
                    history = client.get(f"{path}/{leader['id']}/matches?limit=100").json()
                    if leader["matches"] <= 100:
                        self.assertEqual(len(history), leader["matches"])
                        self.assertEqual(sum(r["shots"] for r in history), leader["shots"])
