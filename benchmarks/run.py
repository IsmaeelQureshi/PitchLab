"""Run from repo root. No production URLs or database overrides accepted."""
import argparse
import os
import sys
from pathlib import Path
import contextlib
import json
import platform
import subprocess as sp
import tempfile
import time
from importlib.metadata import version
from importlib.util import find_spec

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import migrate, main

OUT = ROOT / "benchmarks/results"
BIN = Path(find_spec("pgserver").origin).parent / "pginstall/bin"
for key in list(os.environ):
    if key.startswith("PG") or key == "PITCHLAB_DATABASE_URL":
        del os.environ[key]


def save(name, data):
    (OUT / (name + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False))


def output(*cmd):
    return sp.check_output(cmd, text=True).strip()


@contextlib.contextmanager
def sandbox():
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="plab-") as tmp:
        pg = Path(tmp) / "db"
        sp.run([BIN/"initdb","-D",pg,"-U","pitchlab","--locale=C","-E","UTF8",
                "--auth-host=reject","--auth-local=trust"], check=True, stdout=sp.DEVNULL)
        ctl = [BIN/"pg_ctl","-D",pg]
        sp.run(ctl+["-l",pg/"server.log","-o",f"-c listen_addresses='' -k {tmp}", "start"],check=True)
        try:
            url = f"host={tmp} user=pitchlab dbname=postgres"
            os.environ["PITCHLAB_DATABASE_URL"] = url
            # One consistent snapshot, without exposing the Compose database port.
            snapshot = Path(tmp) / "pitchlab.dump"
            with snapshot.open("wb") as dump:
                sp.run(["docker", "compose", "-f", ROOT/"compose.yaml", "exec", "-T", "db",
                        "pg_dump", "-U", "pitchlab", "-Fc",
                        *(f"--table=public.{t}" for t in migrate.TABLES), "pitchlab"],
                       cwd=ROOT, stdout=dump, check=True)
            sp.run([BIN/"pg_restore", "--no-owner", "--no-privileges", "--exit-on-error",
                    "-d", url, snapshot], check=True)
            with psycopg.connect(url,autocommit=True,prepare_threshold=None) as db:
                if not db.execute("SELECT EXISTS (SELECT FROM shots)").fetchone()[0]:
                    raise ValueError("Import matches into Docker before benchmarking")
                db.execute("ANALYZE")
                yield db
        finally:
            sp.run(ctl+["stop","-m","fast"],check=True)


def metadata(db):
    info = dict(platform=platform.platform(), cpu_count=os.cpu_count(), python=platform.python_version(),
                node=output("node","-v"), commit=output("git","rev-parse","HEAD"),
                packages={k:version(k) for k in ["pgserver","psycopg","uvicorn","fastapi","httpx"]},
                postgres=db.execute("select version()").fetchone()[0],
                settings=dict(db.execute("select name,setting from pg_settings where name in ('shared_buffers','work_mem','jit','fsync','synchronous_commit','max_parallel_workers_per_gather')")),
                routes=sorted(main.app.openapi()["paths"]), utc=time.strftime("%FT%TZ",time.gmtime()))
    if sys.platform == "darwin":
        info.update(cpu=output("sysctl","-n","machdep.cpu.brand_string"), ram=output("sysctl","-n","hw.memsize"))
    tables = [r[0] for r in db.execute("select tablename from pg_tables where schemaname='public' order by 1")]
    assert set(tables)==set(migrate.TABLES)
    info["rows"]={t:db.execute(f"select count(*) from {t}").fetchone()[0] for t in tables}
    info["competitions"],info["season_pairs"]=db.execute("select count(distinct competition_id),count(distinct (competition_id,season_id)) from fixtures join matches on id=match_id").fetchone()
    save("environment", info)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phases", nargs="*", metavar="verify|compare|dp")
    phases = parser.parse_args().phases or ["verify", "compare", "dp"]
    if set(phases) - {"verify", "compare", "dp"}:
        parser.error("Choose verify, compare or dp")
    if "verify" in phases or "compare" in phases:
        from rankings import check, compare
        with sandbox() as db:
            metadata(db)
            if "verify" in phases:
                check(db, save)
            if "compare" in phases:
                compare(save)
    if "dp" in phases:
        sp.run(["node", ROOT / "benchmarks/dp.mjs"], check=True)
