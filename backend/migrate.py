"""Copy the local PitchLab snapshot to an empty Neon database."""
from getpass import getpass
from pathlib import Path

import certifi
import psycopg
from psycopg.conninfo import conninfo_to_dict

from backend.database import DATA

TABLES = ("teams", "players", "matches", "appearances", "shots", "fixtures")


def transfer(source, destination):
    source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    destination.execute(Path(__file__).with_name("schema.sql").read_text())
    for table in TABLES:
        if destination.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
            raise ValueError(f"Destination {table} already contains data. No changes committed.")
    for table in TABLES:
        expected = source.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if not expected:
            raise ValueError(f"Empty source table: {table}")
        with source.cursor().copy(f"COPY {table} TO STDOUT") as reader:
            with destination.cursor().copy(f"COPY {table} FROM STDIN") as writer:
                for block in reader:
                    writer.write(block)
        actual = destination.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        if expected != actual:
            raise ValueError(f"Row count mismatch for {table}")
        print(table, actual, flush=True)


if __name__ == "__main__":
    params = conninfo_to_dict(getpass("Neon direct connection string (hidden): ").strip())
    host = params.get("host", "")
    if not host.endswith(".neon.tech") or "," in host or "-pooler." in host:
        raise SystemExit("Use the direct Neon connection string with pooling off.")
    params["sslmode"] = "verify-full"
    params["sslrootcert"] = certifi.where()
    with psycopg.connect(host=str(DATA), user="pitchlab", dbname="postgres") as local:
        with psycopg.connect(**params) as remote:
            transfer(local, remote)
    print("Migration committed.")
