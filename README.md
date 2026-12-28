# ⚽ PitchLab

*A full-stack soccer analytics dashboard for exploring the chances behind the score*

Compare players and teams, open a match, and see where each shot came from and how likely it was to go in. PitchLab uses [StatsBomb Open Data](https://github.com/hudl/open-data) to connect season rankings to individual shots.

🔗 **[Live Demo](https://pitch-lab-nu.vercel.app/)** · [API Reference](https://pitchlab-lxnw.onrender.com/docs)

**Try the 2022 World Cup final.** Move the slider from minute 78 to 80 to see how Mbappé’s two goals brought France level with Argentina.

---

## 🚀 Key Features

- **Shot maps** — Select a shot to see the player, minute, outcome, and expected goals (xG).
- **Match timeline** — Follow the score and cumulative xG as chances unfold, including extra time.
- **Player and team rankings** — Filter by competition and season, compare two players or teams, and open their match histories.
- **Outcome probabilities** — See how often each team would win or draw if the selected shots were replayed independently.

Scores exclude penalty shootouts and own goals recorded separately from shots.

---

## 🛠 Tech Stack

**Backend**
- Python, FastAPI, and Uvicorn for eight REST endpoints
- PostgreSQL and Psycopg for match storage and rankings
- HTTPX and six Python worker threads for importing StatsBomb events

**Frontend**
- HTML, CSS, and JavaScript for the dashboard
- SVG for interactive shot maps and charts
- Node.js and GitHub Actions for automated checks

## 🌐 Deployment

[Vercel](https://pitch-lab-nu.vercel.app/) serves the frontend and forwards `/api` requests to FastAPI on Render. Neon hosts PostgreSQL.

## 📊 Performance

The [benchmark dataset](benchmarks/results/environment.json) contains 100,864 shots from 3,961 matches across 24 competitions. Both comparisons use local median timings on an Apple M1.

| Operation | Baseline | Optimized |
|---|---:|---:|
| Team rankings, first page, one client | 660 ms | 31 ms |
| Goal distribution for 22 shots | 54.85 ms | 0.356 µs |

[See how the SQL and dynamic programming benchmarks were run](benchmarks/BENCHMARKS.md)

---

<a id="run-locally"></a>
## 🖥 Local Development Setup

With Python 3.12 on macOS or Linux, run the following commands.

```sh
git clone https://github.com/IsmaeelQureshi/PitchLab.git
cd PitchLab
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app
```

Open [PitchLab](http://127.0.0.1:8000/) or the [local API docs](http://127.0.0.1:8000/docs). Match analysis works without a database. For rankings and match histories, [set up PostgreSQL and import matches](backend/README.md).

Run `npm run build` with Node.js 20+ for frontend checks. With PostgreSQL running, use `.venv/bin/python -m unittest discover -s tests/backend` for backend tests.

---

Data provided by [StatsBomb Open Data](https://github.com/hudl/open-data). Keep the StatsBomb logo, attribution, and [data license](frontend/assets/statsbomb-license.pdf) when sharing the project.
