"""Shot analytics across matches already imported into PostgreSQL."""
from typing import Literal

import psycopg
from fastapi import APIRouter, HTTPException, Query

from backend import database

router = APIRouter(tags=["Stored match analytics"])
Sort = Literal["goals", "shots", "xg", "matches", "conversion_pct", "xg_per_shot"]

# One row per participant and fixture, even for players who never took a shot.
SOURCES = {
    "players": """
        SELECT p.id, p.name, a.match_id, a.team_id, a.player_id
        FROM players p JOIN appearances a ON a.player_id = p.id
    """,
    "teams": """
        SELECT t.id, t.name, m.id AS match_id, t.id AS team_id, a.player_id
        FROM matches m JOIN teams t ON t.id IN (m.home_id, m.away_id)
        LEFT JOIN appearances a ON a.match_id = m.id AND a.team_id = t.id
    """,
}
METRICS = """
    count(s.id) AS shots,
    count(*) FILTER (WHERE s.goal) AS goals,
    round(coalesce(sum(s.xg), 0)::numeric, 2)::float8 AS xg,
    round(avg(s.xg)::numeric, 3)::float8 AS xg_per_shot,
    round(100.0 * count(*) FILTER (WHERE s.goal) /
          nullif(count(s.id), 0), 2)::float8 AS conversion_pct
"""


def query(kind, *, q="", sort="goals", limit=25, offset=0, entity_id=None):
    # Only fixed SQL fragments enter the query. All user values are bound.
    history = entity_id is not None
    if history:
        columns = """b.match_id, f.played_on, t.name AS team, o.name AS opponent,
                     b.team_id = m.home_id AS home"""
        joins = """JOIN matches m ON m.id = b.match_id
                   LEFT JOIN fixtures f ON f.match_id=b.match_id
                   JOIN teams t ON t.id = b.team_id
                   JOIN teams o ON o.id = CASE WHEN b.team_id = m.home_id
                                               THEN m.away_id ELSE m.home_id END"""
        where = "b.id = %s"
        group = ", b.match_id, f.played_on, t.name, o.name, b.team_id, m.home_id"
        order = "f.played_on DESC NULLS LAST, b.match_id DESC"
        value = entity_id
    else:
        columns = "count(DISTINCT b.match_id) AS matches"
        joins = ""
        where = "strpos(lower(b.name), lower(%s)) > 0"
        group = ""
        order = {"goals": "goals", "shots": "shots", "matches": "matches",
                 "xg": "coalesce(sum(s.xg), 0)", "xg_per_shot": "avg(s.xg)",
                 "conversion_pct": "count(*) FILTER (WHERE s.goal)::numeric / nullif(count(s.id), 0)"}[sort]
        order += " DESC NULLS LAST, b.name, b.id"
        value = q.strip()

    sql = f"""
        SELECT b.id, b.name, {columns}, {METRICS}
        FROM ({SOURCES[kind]}) b
        LEFT JOIN shots s ON s.match_id = b.match_id AND s.player_id = b.player_id
        {joins}
        WHERE {where}
        GROUP BY b.id, b.name{group}
        ORDER BY {order} LIMIT %s OFFSET %s
    """
    if not database.enabled():
        raise HTTPException(503, "Match database unavailable")
    try:
        with database.connect() as db:
            rows = db.execute(sql, (value, limit, offset)).fetchall()
            if history and not rows:
                table = {"players": "players", "teams": "teams"}[kind]
                if not db.execute(f"SELECT 1 FROM {table} WHERE id=%s", (entity_id,)).fetchone():
                    raise HTTPException(404, "Unknown player or team")
            return rows
    except psycopg.OperationalError as exc:
        raise HTTPException(503, "Match database unavailable") from exc


def register(kind):
    @router.get(f"/{kind}", summary=f"Search and rank {kind}")
    def rankings(q: str = Query("", max_length=100), sort: Sort = "goals",
                 limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
        return query(kind, q=q, sort=sort, limit=limit, offset=offset)

    @router.get(f"/{kind}/{{entity_id}}/matches", summary=f"Match breakdown for {kind}")
    def history(entity_id: int, limit: int = Query(25, ge=1, le=100),
                offset: int = Query(0, ge=0)):
        return query(kind, entity_id=entity_id, limit=limit, offset=offset)


register("players")
register("teams")
