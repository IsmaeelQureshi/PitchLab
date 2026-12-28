"""Run from repo root. No production URLs or database overrides accepted."""
import os
import sys
from pathlib import Path
import contextlib
import json
import platform
import random
import subprocess as sp
import tempfile
import time
from importlib.metadata import version
from importlib.util import find_spec
from time import perf_counter as clock
from unittest.mock import patch

import psycopg

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import migrate, database, analytics, main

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
            with psycopg.connect(host=str(ROOT/".pgdata"),dbname="postgres",user="pitchlab",
                                 options="-c default_transaction_read_only=on") as src, psycopg.connect(url) as dest:
                migrate.transfer(src,dest)
            with psycopg.connect(url,autocommit=True,prepare_threshold=None) as db:
                db.execute("ANALYZE")
                yield db
        finally:
            sp.run(ctl+["stop","-m","fast"],check=True)


def metadata(db):
    info = dict(platform=platform.platform(), cpu_count=os.cpu_count(), python=platform.python_version(),
                node=output("node","-v"), commit=output("git","rev-parse","HEAD"),
                packages={k:version(k) for k in ["pgserver","psycopg","uvicorn","fastapi","httpx","coverage"]},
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


def tests():
    os.environ["COVERAGE_FILE"]=str(OUT.parent/".coverage")
    py=[sys.executable,"-m","coverage"]
    with open(OUT/"python.txt","w") as f:
        sp.run(py+["run","--source=backend","--omit=*/test_*.py","-m","unittest","discover","-s","tests/backend","-v"],stdout=f,stderr=sp.STDOUT,check=True)
    log=OUT/"python.txt"
    log.write_text(log.read_text().replace(str(ROOT), "."))
    sp.run(py+["report"],check=True)
    sp.run(py+["json","-o",OUT/"coverage.json"],check=True)
    with open(OUT/"node.txt","w") as f:
        sp.run(["node","--experimental-test-coverage","--test-coverage-include=frontend/*.js","--test"],stdout=f,stderr=sp.STDOUT,check=True)


def queries(db):
    # Capture SQL from the real handlers, including bound parameters.
    from rankings import original
    baseline=original()
    captured={}
    class Recorder:
        def execute(self,sql,args=()):
            captured[name]=(sql,args)
            return self
        def fetchone(self):
            return None
        def fetchall(self):
            return []
    with patch.object(database,"connect",lambda:contextlib.nullcontext(Recorder())):
        for name,kind,q,offset in [('players','players','',0),('teams','teams','',0),
                                    ('filter','players','messi',0),('page','players','',7500)]:
            baseline.query(kind,q=q,limit=16,offset=offset)
        name='match'
        database.read(3869685)
        name='shots'
        with patch.object(Recorder,'fetchone',return_value=dict(home="A",away="B")):
            database.read(3869685)
        name='season'
        with patch.object(main.statsbomb,'fetch',return_value=[]):
            main.matches(43,106)
    captured["player_filter"]=("SELECT match_id,id,xg FROM shots WHERE player_id=%s ORDER BY match_id,id",(5503,))
    db.execute("CREATE SCHEMA heap")
    for t in migrate.TABLES:
        db.execute(f"CREATE TABLE heap.{t} AS TABLE public.{t}")
        db.execute(f"ANALYZE heap.{t}")
    plans={}
    timings=[]
    rng=random.Random(42)
    for name,(sql,args) in captured.items():
        print('SQL',name,flush=True)
        plans[name]=dict(sql=sql,params=args)
        reference=None
        for schema in ["heap","public"]:
            db.execute("SET search_path TO "+schema)
            rows=db.execute(sql,args).fetchall()
            values=sorted(map(str,rows))
            if reference is not None:
                assert reference==values, name
            reference=values
            plans[name][schema]=db.execute("EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) "+sql,args).fetchone()[0][0]
        for rep in range(21):
            for schema in rng.sample(["heap","public"],2):
                db.execute("SET search_path TO "+schema)
                start=clock()
                rows=db.execute(sql,args).fetchall()
                timings.append(dict(query=name,indexed=schema=="public",rep=rep,rows=len(rows),ms=(clock()-start)*1000))
        save("sql",timings)
        save("plans",plans)
    db.execute("SET search_path TO public")


if __name__=="__main__":
    with sandbox() as db:
        if not sys.argv[1:] or not (OUT/"environment.json").exists():
            metadata(db)
        for phase in sys.argv[1:] or ["tests","sql","candidate","api","ingest","dp","verify","compare"]:
            print(phase,flush=True)
            if phase=="verify":
                from rankings import check
                check(db,save)
            elif phase=="compare":
                from rankings import compare
                compare(db,save)
            elif phase=="tests": tests()
            elif phase=="sql": queries(db)
            elif phase=="candidate":
                from candidate import measure
                measure(db,save)
            elif phase=="api":
                from service import measure
                measure(save,baseline=True)
            elif phase=="ingest":
                from replay import measure
                measure(db,save)
            elif phase=="dp": sp.run(["node","benchmarks/dp.mjs"],check=True)
            else: raise ValueError(phase)
