import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

DATA = Path(__file__).resolve().parents[1] / ".pgdata"


def enabled():
    return bool(os.getenv("PITCHLAB_DATABASE_URL")) or (DATA / "PG_VERSION").exists()


def connect():
    url = os.getenv("PITCHLAB_DATABASE_URL")
    options = {} if url else dict(host=str(DATA), dbname="postgres", user="pitchlab")
    return psycopg.connect(url or "", **options, row_factory=dict_row, connect_timeout=5)


def initialize():
    with connect() as db:
        db.execute(Path(__file__).with_name("schema.sql").read_text())


def save(match_id, game):
    # A transaction publishes the match and all its shots together.
    with connect() as db, db.cursor() as cur:
        cur.executemany("INSERT INTO teams VALUES (%s,%s) ON CONFLICT DO NOTHING",
                        sorted(zip(game["team_ids"], game["teams"])))
        cur.execute("INSERT INTO matches VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                    (match_id, *game["team_ids"]))
        if not cur.rowcount:
            return
        roster = sorted(game["players"].items())
        cur.executemany("INSERT INTO players VALUES (%s,%s) ON CONFLICT DO NOTHING",
                        [(pid, name) for pid, (name, _) in roster])
        cur.executemany("INSERT INTO appearances VALUES (%s,%s,%s)",
                        [(match_id, pid, tid) for pid, (_, tid) in roster])
        cur.executemany("""INSERT INTO shots
            (match_id,id,player_id,minute,x,y,xg,body_part,goal)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            [(match_id, s["id"], pid, s["minute"], s["x"], s["y"], s["xg"],
              s["bodyPart"], s["goal"]) for s, pid in zip(game["shots"], game["shooters"], strict=True)])


def read(match_id):
    with connect() as db:
        row = db.execute("""SELECT h.name AS home, a.name AS away, f.played_on AS date,
            f.metadata->'competition'->>'competition_name' AS competition FROM matches m
            LEFT JOIN fixtures f ON f.match_id=m.id
            JOIN teams h ON h.id=m.home_id JOIN teams a ON a.id=m.away_id
            WHERE m.id=%s""", (match_id,)).fetchone()
        if not row:
            return None
        shots = db.execute("""SELECT s.id, p.name AS player, s.minute, s.x, s.y,
            s.xg, s.body_part AS "bodyPart", s.goal,
            CASE WHEN a.team_id=m.home_id THEN 'home' ELSE 'away' END AS team
            FROM shots s JOIN appearances a USING (match_id, player_id)
            JOIN players p ON p.id=s.player_id JOIN matches m ON m.id=s.match_id
            WHERE s.match_id=%s ORDER BY s.id""", (match_id,)).fetchall()
        return {"date": row["date"], "competition": row["competition"], "teams": [row["home"], row["away"]], "shots": shots}


if __name__ == "__main__":
    initialize()
