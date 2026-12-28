"""Edge cases independent of the imported catalog. All writes use temporary tables."""
from contextlib import nullcontext
from typing import get_args
from unittest import TestCase, skipUnless
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend import analytics, database, main


class RankingValidation(TestCase):
    def test_invalid_parameters(self):
        with TestClient(main.app) as client:
            for params in ({"limit": 0}, {"limit": 101}, {"offset": -1},
                           {"sort": "name"}, {"q": "a" * 101}):
                with self.subTest(params=params):
                    self.assertEqual(client.get("/teams", params=params).status_code, 422)


@skipUnless(database.enabled(), "requires PostgreSQL")
class TeamRankingTests(TestCase):
    def setUp(self):
        self.db = database.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""
            CREATE TEMP TABLE teams(id integer, name text);
            CREATE TEMP TABLE matches(id integer, home_id integer, away_id integer);
            CREATE TEMP TABLE appearances(match_id integer, team_id integer, player_id integer);
            CREATE TEMP TABLE shots(match_id integer, player_id integer, goal boolean, xg float8);
            INSERT INTO pg_temp.teams VALUES
                (1,'Alpha'),(2,'Beta'),(3,'Twin'),(4,'Twin'),(5,'Unused');
            INSERT INTO pg_temp.matches VALUES (10,1,2),(11,3,4),(12,2,1);
            INSERT INTO pg_temp.appearances VALUES (10,1,20),(10,2,21),(12,2,20),(11,3,22);
            INSERT INTO pg_temp.shots VALUES (10,20,false,0.1001),(12,20,false,0.1002);
        """)
        conn = patch.object(database, "connect", return_value=nullcontext(self.db))
        conn.start()
        self.addCleanup(conn.stop)

    def test_no_shots_no_appearances_and_ties(self):
        for sort in get_args(analytics.Sort):
            with self.subTest(sort=sort):
                rows = analytics.query("teams", sort=sort)
                self.assertEqual(len(rows), 4)
                self.assertEqual([r["id"] for r in rows[-2:]], [3, 4])
                for row in rows[-2:]:
                    self.assertEqual((row["matches"],row["shots"],row["goals"],row["xg"]), (1,0,0,0))
                    self.assertIsNone(row["xg_per_shot"])
                    self.assertIsNone(row["conversion_pct"])
                self.assertEqual(analytics.query("teams", q="  tWiN ", sort=sort,
                                                 limit=1, offset=1), [rows[-1]])

    def test_order_before_rounding_and_players_switching_teams(self):
        for sort in ("xg", "xg_per_shot"):
            with self.subTest(sort=sort):
                rows = analytics.query("teams", sort=sort)
                self.assertEqual([r["id"] for r in rows[:2]], [2,1])
                self.assertEqual([r[sort] for r in rows[:2]], [0.1,0.1])
                self.assertEqual([r["shots"] for r in rows[:2]], [1,1])
                self.assertEqual([r["matches"] for r in rows[:2]], [2,2])

    def test_filtered_ranking_and_history(self):
        self.db.execute("""
            ALTER TABLE pg_temp.shots ADD COLUMN id serial;
            CREATE TEMP TABLE fixtures(match_id integer, competition_id integer,
                                       season_id integer, played_on date);
            INSERT INTO pg_temp.fixtures VALUES
                (10,1,5,'2020-01-01'),(11,2,5,'2020-02-02'),(12,1,6,'2021-01-01');
            CREATE TEMP TABLE players(id integer, name text);
            INSERT INTO pg_temp.players VALUES (20,'Lee'),(21,'John'),(22,'Alex');
        """)
        for kind, entity in (("teams",1), ("players",20)):
            for sort in get_args(analytics.Sort):
                for ascending in (True,False):
                    rows = analytics.query(kind,competition_id=1,season_id=5,sort=sort,ascending=ascending)
                    self.assertEqual(len(rows),2)
                    self.assertEqual(sum(r['shots'] for r in rows),1)
                    self.assertTrue(all(r['matches']==1 for r in rows))
                    if sort=='shots':
                        self.assertEqual(rows[0]['shots'],int(not ascending))
            history = analytics.query(kind,entity_id=entity,competition_id=1,season_id=6)
            self.assertEqual([row['match_id'] for row in history],[12])
            self.assertEqual(analytics.query(kind,competition_id=2,season_id=6),[])
