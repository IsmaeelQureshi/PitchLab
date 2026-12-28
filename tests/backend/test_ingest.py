import unittest
from unittest.mock import patch

from backend import ingest


class ImportTests(unittest.TestCase):
    def test_goal_line_overrun(self):
        shot = {"type": {"name": "Shot"}, "period": 1, "location": [120.5, 79.6],
                "team": self.events[0]["team"], "player": {"name": "Test"},
                "minute": 30, "shot": {"statsbomb_xg": 0.00018,
                "body_part": {"name": "Right Foot"}, "outcome": {"name": "Off T"}}}
        result = ingest.statsbomb.normalize(self.events + [shot])["shots"][0]
        self.assertEqual(result["x"], 105)
        self.assertEqual(result["xg"], 0.00018)
        shot["location"][0] = 121
        with self.assertRaises(ValueError):
            ingest.statsbomb.normalize(self.events + [shot])

    def setUp(self):
        self.fixture = {"match_id": 42, "home_team": {"home_team_id": 1},
                        "away_team": {"away_team_id": 2}}
        self.events = [
            {"type": {"name": "Starting XI"}, "team": {"name": name, "id": tid}, "period": 1}
            for name, tid in [("Away", 2), ("Home", 1)]
        ]

    @patch("backend.ingest.database.save")
    @patch("backend.ingest.download")
    def test_fixture_order(self, download, save):
        download.return_value = self.events
        ingest.import_match(None, self.fixture)
        game = save.call_args.args[1]
        self.assertEqual(game["team_ids"], [1, 2])
        self.assertEqual(game["teams"], ["Home", "Away"])

    @patch("backend.ingest.database.save")
    @patch("backend.ingest.download")
    def test_wrong_teams_do_not_commit(self, download, save):
        download.return_value = self.events
        self.fixture["home_team"]["home_team_id"] = 3
        with self.assertRaises(ValueError):
            ingest.import_match(None, self.fixture)
        save.assert_not_called()
