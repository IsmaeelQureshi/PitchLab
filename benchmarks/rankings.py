"""Compare against the exact pre-change handler, using the isolated cluster."""
import contextlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import get_args
from unittest.mock import patch
from backend import main, analytics, database

BASE = "fa0e98bdf28cd619bc07af5d2d0623235adf67c9"


def original():
    import importlib.util
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"original.py"
        path.write_bytes(subprocess.check_output(["git","show",BASE+":backend/analytics.py"]))
        spec = importlib.util.spec_from_file_location("original",path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def check(db,save):
    from fastapi.testclient import TestClient
    before=original()
    cases=[]
    filters=["", "  ", "a", "  aRgEnTiNa ", "United", "é", "women", "%", "_", "'", "zz-no-match"]
    # Fetch the full reference order once per sort. Name filtering cannot
    # affect aggregation within a team. Ask PostgreSQL for literal matches.
    with TestClient(main.app) as client:
        for sort in get_args(analytics.Sort):
            old=before.query("teams",sort=sort,limit=100000)
            new=analytics.query("teams",sort=sort,limit=100000)
            assert old==new, (sort,[(a,b) for a,b in zip(old,new) if a!=b][:2])
            for q in filters:
                ids={x[0] for x in db.execute("SELECT id FROM teams WHERE strpos(lower(name),lower(%s))>0",(q.strip(),))}
                expected=[r for r in old if r["id"] in ids]
                for limit,offset in [(1,0),(16,0),(16,15),(100,0),(25,max(0,len(expected)-1)),(16,len(expected)+1)]:
                    params=dict(sort=sort,q=q,limit=limit,offset=offset)
                    resp=client.get("/teams",params=params)
                    assert resp.status_code==200 and resp.json()==expected[offset:offset+limit], params
                    cases.append(dict(**params,returned=len(resp.json())))
            print("verified",sort,len(old),len(cases),flush=True)
    save("equivalence",dict(base=BASE,teams=len(old),cases=cases))


def compare(db,save):
    from service import measure,routes
    previous=original()
    for variant,fn in [('before',previous.query),('after',analytics.query)]:
        print(variant,flush=True)
        with patch.object(analytics,'query',fn):
            save("plan_"+variant,plan(db,fn))
        measure(lambda _,data:save("api_"+variant,data), baseline=variant=="before",
                paths=routes if variant=="after" else [routes[5]])


def plan(db,fn):
    class Capture:
        def execute(self,sql,args):
            self.plan=db.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) "+sql,args).fetchone()[0]
            return self
        def fetchall(self): return []
    c=Capture()
    with patch.object(database,'connect',lambda:contextlib.nullcontext(c)):
        fn('teams',limit=16)
    return c.plan
