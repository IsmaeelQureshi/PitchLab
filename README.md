# ⚽ PitchLab

*A full-stack soccer analytics dashboard for exploring the chances behind the score*

Compare players and teams, open a match, and see where each shot came from and how likely it was to go in. PitchLab uses StatsBomb Open Data to connect season rankings to individual shots.

🔗 **[Live Site](https://pitch-lab-nu.vercel.app/)**

**Try the 2022 World Cup final.** Move the slider from minute 78 to 80 to see how Mbappé’s two goals brought France level with Argentina.

## 🚀 Key Features

- **Shot maps** — Select a shot to see the player, minute, outcome, and expected goals (xG).
- **Match timeline** — Follow the score and cumulative xG as chances unfold, including extra time.
- **Player and team rankings** — Filter by competition and season, compare two players or teams, and open their match histories.
- **Outcome probabilities** — See how often each team would win or draw if the selected shots were replayed independently.

Scores exclude penalty shootouts and own goals recorded separately from shots.

## 🛠 Tech Stack

| Component | Technologies |
|---|---|
| Frontend | JavaScript, HTML, CSS, SVG |
| Backend | Python, FastAPI, Uvicorn |
| Database | PostgreSQL, Psycopg |
| Testing & CI | Node.js, GitHub Actions |
| Deployment | Vercel (frontend), Render (API), Neon (database) |

## 📊 Performance

The benchmark dataset contains 100,864 shots from 3,961 matches across 24 competitions. Both comparisons use local median timings on an Apple M1.

| Operation | Baseline | Optimized |
|---|---:|---:|
| Team rankings, first page, one client | 660 ms | 31 ms |
| Goal distribution for 22 shots | 54.85 ms | 0.356 µs |

## 🖥 Local Development Setup

**With Docker Desktop** run `docker compose up --build --wait` from the project root, then open `http://127.0.0.1:8000`. This starts FastAPI and a separate local PostgreSQL database. The World Cup final is bundled. Rankings start empty until you load matches from the catalog.

Use `docker compose down` to stop the services and keep imported matches. To import the full dataset (several GB of downloads), run `docker compose exec app python -m backend.ingest` while the services are running.

**Without Docker** run these commands from the project root with Python 3.12 on macOS or Linux.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app
```

Open PitchLab at `localhost:8000`. Match analysis works without a database. For rankings and match histories, follow the setup steps in `backend/README.md`.

Run `npm run build` with Node.js 20+ for frontend checks. With PostgreSQL running, use `.venv/bin/python -m unittest discover -s tests/backend` for backend tests.

Data provided by StatsBomb Open Data. Keep the StatsBomb logo, attribution, and data license when sharing the project.
