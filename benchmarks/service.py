"""Measure the default team rankings page over local HTTP."""
import socket
import subprocess
import sys
from statistics import median
from time import perf_counter

import httpx

PATH = "/teams?limit=16"
SERVER = """
import sys
import uvicorn
from fastapi import FastAPI
from backend import analytics
if sys.argv[2] == "before":
    from benchmarks.rankings import original
    analytics = original()
app = FastAPI()
app.include_router(analytics.router)
uvicorn.run(app, fd=int(sys.argv[1]), log_level="error")
"""


def measure(variant):
    batches = []
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen()
        url = f"http://127.0.0.1:{sock.getsockname()[1]}{PATH}"
        proc = subprocess.Popen([sys.executable, "-c", SERVER, str(sock.fileno()), variant],
                                pass_fds=[sock.fileno()])
        try:
            with httpx.Client(timeout=30, trust_env=False) as client:
                if not client.get(url).raise_for_status().json():
                    raise ValueError("No teams in local snapshot")
                for batch in range(3):
                    observations = []
                    start = perf_counter()
                    for _ in range(16):
                        t = perf_counter()
                        response = client.get(url).raise_for_status()
                        if not response.json():
                            raise ValueError("Empty rankings")
                        observations.append(dict(ms=(perf_counter()-t)*1000, status=response.status_code))
                    batches.append(dict(path=PATH, level=1, batch=batch,
                                        seconds=perf_counter()-start, observations=observations))
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    latency = median(o["ms"] for b in batches for o in b["observations"])
    print(f"{variant} median: {latency:.2f} ms", flush=True)
    return {"warm": batches}
