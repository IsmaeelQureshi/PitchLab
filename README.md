# PitchLab

[Open PitchLab](https://pitch-lab-nu.vercel.app/) · [API reference](https://pitchlab-lxnw.onrender.com/docs) · [Backend setup](backend/README.md)

PitchLab lets you trace a player or team's shooting record down to individual chances. Search the rankings, open a fixture, and select any shot to see who took it, where it came from, and how likely it was to go in.

## Explore a match

Argentina took 20 shots to France’s 10 in the 2022 World Cup final. France created better chances on average, with 0.227 expected goals (xG) per shot against Argentina’s 0.138.

Open the match report and move the minute slider from **78 to 80** to see how Mbappé’s two goals changed the game. The shot map, score, cumulative xG chart, and probabilities update together. Select a time on the chart to move the slider. Use **Select match** to browse by competition and season.

In **Players** or **Teams**, rank by matches, goals, shots, xG, xG per shot, or conversion rate. Filter by competition and season, sort a column, or check two names to compare their totals. Select a name for match history, then a fixture for its shot map. On phones, use **Rank by** to change the visible metric.

## Data and methods

The local PostgreSQL snapshot contains **100,864 shots from 3,961 matches** across 24 competitions, with 9,912 players and 354 teams. Coverage varies by season. Rankings reflect imported matches only.

PitchLab uses each shot’s StatsBomb xG as its scoring probability. A dynamic programming algorithm calculates the probability of each possible goal total for both teams, then combines the totals to get win, draw, and loss probabilities. These describe replays of the selected chances assuming independent shots. Rebounds and changing tactics can violate that assumption.

The score counts goals recorded as shots, including extra time and in-match penalties. It excludes shootouts and separately recorded own goals. Both teams attack to the right on the map.

## Architecture

- **Frontend** — JavaScript and SVG render the report and recalculate it in the browser. Vercel forwards requests under `/api` to FastAPI on Render.
- **Backend** — Eight FastAPI endpoints serve the catalog, match data, rankings, and histories. PostgreSQL on Neon stores the data and computes rankings with SQL.
- **Import pipeline** — A six-worker Python importer downloads StatsBomb events, validates team IDs, and saves each match in one transaction. Interrupted imports resume by skipping stored match IDs.

## Performance

- [Team rankings](benchmarks/LEADERBOARD.md) — Aggregating shots by team before joining match totals cut median response time for the default rankings page from **660 ms to 31 ms** (95.3%) in a local single-client benchmark. All 396 comparisons across sorting, search, and pagination passed.
- [Scoring probabilities](benchmarks/BENCHMARKS.md) — For 22 shots, dynamic programming computed the goal distribution in **0.36 µs** per call locally. Enumerating all 4,194,304 outcomes took 54.85 ms. The probabilities agreed within 10⁻¹⁰.

## Run locally

Use Python 3.12 to serve the dashboard and API together.

```sh
git clone https://github.com/IsmaeelQureshi/PitchLab.git
cd PitchLab
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app
```

Open [PitchLab](http://127.0.0.1:8000/) or the [API docs](http://127.0.0.1:8000/docs). Match analysis works without a database. For rankings and histories, follow the [PostgreSQL and bulk import instructions](backend/README.md).

With Node.js 20 or later, run `npm run build` for JavaScript syntax checks and tests. With the Python environment and database running, use `.venv/bin/python -m unittest discover -s tests/backend` for backend tests.

<details>
<summary>Import and export shot data</summary>

**Export JSON** saves all shots in the active match, including hidden shots. **Import JSON** reads a local array of up to 5,000 shots (2 MB). Example file

```json
[{"x":96,"y":35,"minute":21,"team":"home","player":"A. Morgan","bodyPart":"foot","goal":true,"xg":0.35}]
```

Use a 105 × 68 m pitch attacking toward (105, 34), minutes 0–130, teams `home` or `away`, and body parts `foot`, `head`, or `other`. Only `xg` is optional. If omitted, PitchLab uses an uncalibrated estimate based on distance, angle, and body part.

</details>

## Credits

Data provided by [StatsBomb Open Data](https://github.com/hudl/open-data). Keep the StatsBomb logo, attribution, and [data license](frontend/assets/statsbomb-license.pdf) when sharing the project. Run `npm run data:refresh` to rebuild the bundled final from its pinned source.
