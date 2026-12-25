from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import random
from threading import Thread
from time import perf_counter as clock, sleep

import httpx
from backend import ingest, database


def measure(db, save):
    cache = Path(__file__).parent / "cache"
    fixtures = json.loads((cache / "fixtures.json").read_bytes())
    payload = {f"/events/{f['match_id']}.json": (cache / f"{f['match_id']}.json").read_bytes()
               for f in fixtures}
    class Replay(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        def log_message(self,*args):
            pass
        def do_GET(self):
            data=payload[self.path]
            sleep(.075)
            self.send_response(200)
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    class Memory:
        def get(self,path):
            return httpx.Response(200,content=payload['/'+path],request=httpx.Request("GET","http://localhost/"+path))

    # A separate schema is used for writes even inside the disposable cluster.
    db.execute("CREATE SCHEMA replay")
    import os
    old=os.environ["PITCHLAB_DATABASE_URL"]
    os.environ["PITCHLAB_DATABASE_URL"]=old+" options=-csearch_path=replay"
    database.initialize()
    server=ThreadingHTTPServer(("127.0.0.1",0),Replay)
    Thread(target=server.serve_forever,daemon=True).start()
    result=[]
    rng=random.Random(42)
    try:
        assert db.execute("SELECT to_regclass('replay.shots')").fetchone()[0]
        expected=None
        for mode in ["memory","http75"]:
            for rep in range(6):
                for n in rng.sample([1,2,4,6],4):
                    db.execute("TRUNCATE replay.shots,replay.appearances,replay.matches,replay.teams,replay.players")
                    with httpx.Client(base_url=f"http://127.0.0.1:{server.server_port}/",trust_env=False) as http:
                        client=Memory() if mode=="memory" else http
                        t=clock()
                        if n==1:
                            for f in fixtures:
                                ingest.import_match(client,f)
                        else:
                            with ThreadPoolExecutor(n) as pool:
                                list(pool.map(lambda f: ingest.import_match(client,f),fixtures))
                        duration=clock()-t
                    shots=db.execute("SELECT * FROM replay.shots ORDER BY match_id,id").fetchall()
                    count=db.execute("SELECT count(*) FROM replay.matches").fetchone()[0]
                    if expected is None: expected=shots
                    assert shots==expected and count==len(fixtures)
                    result.append(dict(mode=mode,rep=rep,workers=n,matches=count,shots=len(shots),
                                       seconds=duration,matches_s=count/duration,shots_s=len(shots)/duration))
                save("ingest",result)
                print(mode,rep,flush=True)
    finally:
        server.shutdown()
        server.server_close()
        os.environ["PITCHLAB_DATABASE_URL"]=old
