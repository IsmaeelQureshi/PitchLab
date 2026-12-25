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


# Count fixtures separately so teams with no shots still appear. Sort on
# unrounded values and only round the displayed metrics, as in METRICS.
def team_rankings_sql(sort: Sort, direction="DESC", scoped=False) -> str:
    order = {
        "goals": "goals", "shots": "shots", "matches": "p.matches",
        "xg": "coalesce(s.total_xg, 0)", "xg_per_shot": "s.mean_xg",
        "conversion_pct": "s.conversion",
    }[sort]
    # Restrict both aggregates to the same fixtures before grouping.
    matches = "eligible" if scoped else "matches"
    scope = "JOIN eligible e ON e.id = s.match_id" if scoped else ""
    return f"""
        {" " if scoped else "WITH"} played AS (
            SELECT team_id, count(*) AS matches
            FROM (SELECT home_id AS team_id FROM {matches}
                  UNION ALL SELECT away_id FROM {matches}) sides
            GROUP BY team_id
        ), totals AS (
            SELECT a.team_id, count(*) AS shots,
                   count(*) FILTER (WHERE s.goal) AS goals,
                   sum(s.xg) AS total_xg, avg(s.xg) AS mean_xg,
                   count(*) FILTER (WHERE s.goal)::numeric / count(*) AS conversion,
                   round(100.0 * count(*) FILTER (WHERE s.goal) / count(*), 2)::float8 AS conversion_pct
            FROM shots s JOIN appearances a USING (match_id, player_id)
            {scope}
            GROUP BY a.team_id
        )
        SELECT t.id, t.name, p.matches, coalesce(s.shots, 0) AS shots,
               coalesce(s.goals, 0) AS goals,
               round(coalesce(s.total_xg, 0)::numeric, 2)::float8 AS xg,
               round(s.mean_xg::numeric, 3)::float8 AS xg_per_shot,
               s.conversion_pct
        FROM teams t JOIN played p ON p.team_id = t.id
        LEFT JOIN totals s ON s.team_id = t.id
        WHERE strpos(lower(t.name), lower(%s)) > 0
        ORDER BY {order} {direction} NULLS LAST, t.name, t.id LIMIT %s OFFSET %s
    """


def analytics_sql(kind, sort, history, ascending=False, scoped=False):
    direction = "ASC" if ascending else "DESC"
    if kind == "teams" and not history:
        return team_rankings_sql(sort, direction, scoped)

    # Only fixed SQL fragments enter the query. All user values are bound.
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
    else:
        columns = "count(DISTINCT b.match_id) AS matches"
        joins = ""
        where = "strpos(lower(b.name), lower(%s)) > 0"
        group = ""
        order = {"goals": "goals", "shots": "shots", "matches": "matches",
                 "xg": "coalesce(sum(s.xg), 0)", "xg_per_shot": "avg(s.xg)",
                 "conversion_pct": "count(*) FILTER (WHERE s.goal)::numeric / nullif(count(s.id), 0)"}[sort]
        order += f" {direction} NULLS LAST, b.name, b.id"

    scope = "JOIN eligible e ON e.id = b.match_id" if scoped else ""
    return f"""
        SELECT b.id, b.name, {columns}, {METRICS}
        FROM ({SOURCES[kind]}) b
        {scope}
        LEFT JOIN shots s ON s.match_id = b.match_id AND s.player_id = b.player_id
        {joins}
        WHERE {where}
        GROUP BY b.id, b.name{group}
        ORDER BY {order} LIMIT %s OFFSET %s
    """


def query(kind, *, q="", sort="goals", limit=25, offset=0, entity_id=None,
          competition_id=None, season_id=None, ascending=False):
    history = entity_id is not None
    value = entity_id if history else q.strip()
    clauses, params = [], []
    for field, number in (("competition_id", competition_id), ("season_id", season_id)):
        if number is not None:
            clauses.append(f"f.{field} = %s")
            params.append(number)
    sql = analytics_sql(kind, sort, history, ascending, bool(clauses))
    if clauses:
        eligible = f"""WITH eligible AS (
            SELECT m.* FROM matches m JOIN fixtures f ON f.match_id=m.id
            WHERE {' AND '.join(clauses)}
        )"""
        if kind == "teams" and not history:
            sql = eligible + ", " + sql
        else:
            sql = eligible + sql
    if not database.enabled():
        raise HTTPException(503, "Match database unavailable")
    try:
        with database.connect() as db:
            rows = db.execute(sql, (*params, value, limit, offset)).fetchall()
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
                 competition_id: int | None = Query(None, ge=0),
                 season_id: int | None = Query(None, ge=0),
                 direction: Literal["asc", "desc"] = "desc",
                 limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0)):
        return query(kind, q=q, sort=sort, limit=limit, offset=offset,
                     competition_id=competition_id, season_id=season_id, ascending=direction=="asc")

    @router.get(f"/{kind}/{{entity_id}}/matches", summary=f"Match breakdown for {kind}")
    def history(entity_id: int, competition_id: int | None = Query(None, ge=0),
                season_id: int | None = Query(None, ge=0), limit: int = Query(25, ge=1, le=100),
                offset: int = Query(0, ge=0)):
        return query(kind, entity_id=entity_id, limit=limit, offset=offset,
                     competition_id=competition_id, season_id=season_id)


register("players")
register("teams")
