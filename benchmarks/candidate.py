"""Isolated experiment for the default goals leaderboard only."""
import json
import random
from pathlib import Path
from time import perf_counter


def measure(db,save):
    root = Path(__file__).parent
    baseline=json.loads((root/'results/plans.json').read_text())['teams']
    sql={'baseline':baseline['sql'],'candidate':(root/'team.sql').read_text()}
    params=baseline['params']
    all_rows=[db.execute(query,("",100000,0)).fetchall() for query in sql.values()]
    assert all_rows[0]==all_rows[1] and len(all_rows[0])>0
    plans={key:db.execute("EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) "+query,params).fetchone()[0][0]
           for key,query in sql.items()}
    data=[]
    rng=random.Random(42)
    for rep in range(21):
        for key in rng.sample(list(sql),2):
            start=perf_counter()
            rows=db.execute(sql[key],params).fetchall()
            ms=(perf_counter()-start)*1000
            assert rows==all_rows[0][:params[1]]
            data.append(dict(rep=rep,key=key,ms=ms))
    save("candidate",dict(all_equal=len(all_rows[0]),plans=plans,timings=data))
