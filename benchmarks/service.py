"""One fresh Uvicorn process per cold observation. Closed-loop HTTP load."""
import asyncio
import json
import os
import socket
import subprocess
import sys
from time import perf_counter as clock

import httpx

routes = ["/competitions", "/competitions/43/seasons/106/matches",
          "/matches/3869685/shots", "/matches/3869685/summary",
          "/players?limit=16", "/teams?limit=16",
          "/players/5503/matches?limit=16", "/teams/779/matches?limit=16"]


async def exercise(save, baseline, paths):
    rows = []
    cold = []
    async with httpx.AsyncClient(timeout=30,trust_env=False) as client:
        async def request(path):
            start = clock()
            try:
                response = await client.get(base + path)
                code = response.status_code
                if code == 200 and not response.json():
                    code = "empty"
            except (httpx.HTTPError, ValueError) as exc:
                code = type(exc).__name__
            return dict(ms=(clock()-start)*1000, status=code)

        for rep in range(3):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1",0))
                sock.listen(256)
                base = "http://127.0.0.1:"+str(sock.getsockname()[1])
                start = clock()
                proc = subprocess.Popen([sys.executable,"-c", """
import uvicorn, sys
from backend import main, statsbomb, analytics
if sys.argv[2]=="before":
    from benchmarks.rankings import original
    analytics.query=original().query
def offline(*args, **kwargs):
    raise RuntimeError("Benchmark blocked external fetch")
statsbomb.fetch = offline
uvicorn.run(main.app, fd=int(sys.argv[1]), log_level="error")
""",str(sock.fileno()), "before" if baseline else "after"],pass_fds=[sock.fileno()])
                try:
                    first=await request(routes[3])
                    cold.append(dict(rep=rep,path=routes[3],ms=(clock()-start)*1000,status=first["status"]))
                    assert first["status"]==200,first
                    if rep<2:
                        continue
                    for path in paths:
                        print(path,flush=True)
                        for level in (1,4,8):
                            warm = await asyncio.gather(*(request(path) for _ in range(level)))
                            assert all(w['status']==200 for w in warm),warm
                            async def worker():
                                return [await request(path) for _ in range(16//level)]
                            for batch in range(3):
                                t=clock()
                                results=await asyncio.gather(*(worker() for _ in range(level)))
                                rows.append(dict(path=path,level=level,batch=batch,seconds=clock()-t,
                                                 observations=sum(results,[])))
                        save("api",dict(cold=cold,warm=rows))
                finally:
                    proc.terminate()
                    proc.wait(timeout=15)


def measure(save, baseline=False, paths=routes):
    asyncio.run(exercise(save, baseline, paths))
