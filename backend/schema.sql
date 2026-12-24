CREATE TABLE IF NOT EXISTS teams (id bigint PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS players (id bigint PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS matches (
    id bigint PRIMARY KEY,
    home_id bigint NOT NULL REFERENCES teams,
    away_id bigint NOT NULL REFERENCES teams,
    CHECK (home_id <> away_id)
);
CREATE TABLE IF NOT EXISTS appearances (
    match_id bigint REFERENCES matches ON DELETE CASCADE,
    player_id bigint REFERENCES players,
    team_id bigint NOT NULL REFERENCES teams,
    PRIMARY KEY (match_id, player_id)
);
CREATE TABLE IF NOT EXISTS shots (
    match_id bigint,
    id integer,
    player_id bigint NOT NULL,
    minute integer NOT NULL CHECK (minute >= 0),
    x double precision NOT NULL CHECK (x BETWEEN 0 AND 105),
    y double precision NOT NULL CHECK (y BETWEEN 0 AND 68),
    xg double precision NOT NULL CHECK (xg BETWEEN 0 AND 1),
    body_part text NOT NULL,
    goal boolean NOT NULL,
    PRIMARY KEY (match_id, id),
    FOREIGN KEY (match_id, player_id) REFERENCES appearances ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS shots_player_idx ON shots(player_id);
CREATE INDEX IF NOT EXISTS appearances_team_idx ON appearances(team_id);

CREATE TABLE IF NOT EXISTS fixtures (
    match_id bigint PRIMARY KEY,
    competition_id bigint NOT NULL,
    season_id bigint NOT NULL,
    played_on date NOT NULL,
    metadata jsonb NOT NULL
);
CREATE INDEX IF NOT EXISTS fixtures_season_idx ON fixtures(competition_id, season_id);
