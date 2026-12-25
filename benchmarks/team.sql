-- Count fixtures independently so zero-shot teams still have match totals.
WITH played AS (
    SELECT team_id, count(*) AS matches
    FROM (SELECT home_id AS team_id FROM matches
          UNION ALL SELECT away_id FROM matches) sides
    GROUP BY team_id
), totals AS (
    SELECT a.team_id, count(*) AS shots,
           count(*) FILTER (WHERE goal) AS goals,
           round(sum(xg)::numeric,2)::float8 AS xg,
           round(avg(xg)::numeric,3)::float8 AS xg_per_shot,
           round(100.0 * count(*) FILTER (WHERE goal) / count(*),2)::float8 AS conversion_pct
    FROM shots JOIN appearances a USING (match_id,player_id)
    GROUP BY a.team_id
)
SELECT t.id,t.name,p.matches,coalesce(s.shots,0) AS shots,
       coalesce(s.goals,0) AS goals,coalesce(s.xg,0::float8) AS xg,
       s.xg_per_shot,s.conversion_pct
FROM teams t JOIN played p ON p.team_id=t.id
LEFT JOIN totals s ON s.team_id=t.id
WHERE strpos(lower(t.name),lower(%s))>0
ORDER BY goals DESC NULLS LAST,t.name,t.id LIMIT %s OFFSET %s
