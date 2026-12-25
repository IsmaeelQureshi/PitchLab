"""Fetch each public fixture once. Never benchmark the upstream provider."""
import hashlib
import json
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parent
cache = root / "cache"
cache.mkdir(exist_ok=True)
revision = "4b73468fc5b0f1950f9f66fada70ad3a4f9327cb"
hashes = {}


def get(name):
    path = cache / name.split("/")[-1]
    if not path.exists():
        data = subprocess.check_output(["curl", "-fsS", "--retry", "2", "--max-time", "60",
                                        f"https://raw.githubusercontent.com/hudl/open-data/{revision}/data/{name}"])
        json.loads(data)
        path.write_bytes(data)
    data = path.read_bytes()
    hashes[name] = hashlib.sha256(data).hexdigest()
    return json.loads(data)


fixtures = sorted(get("matches/43/106.json"), key=lambda f: f["match_id"])[-12:]
for f in fixtures:
    print(f["match_id"], flush=True)
    get(f"events/{f['match_id']}.json")
(cache / "fixtures.json").write_text(json.dumps(fixtures))
(root / "results/inputs.json").write_text(json.dumps(dict(revision=revision, sha256=hashes), indent=2))
