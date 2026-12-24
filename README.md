# PitchLab

[Open the dashboard](https://pitch-lab-nu.vercel.app/)

Argentina took twice as many shots as France in the 2022 World Cup final (20 to 10), but the teams finished extra time level at 3–3. France averaged 0.227 expected goals per shot, compared with Argentina’s 0.138. The shootout is excluded.

Try moving the minute slider to 78, then to 80. Select Mbappé’s two goals in the shot log to compare the chances. The map, totals, and outcome probabilities update together as you filter.

Use **Find a match** to load another game from StatsBomb Open Data. Coverage varies by season. Reloading the page restores the final.

## Run locally

For player and team rankings, follow the [FastAPI and PostgreSQL setup](backend/README.md) and open http://127.0.0.1:8000/. The standalone version below supports match analysis only.

Install **Node.js 20 or later**, then run:

```sh
git clone https://github.com/IsmaeelQureshi/PitchLab.git
cd PitchLab
npm start
```

Open [**http://127.0.0.1:4173**](http://127.0.0.1:4173). Press **Ctrl+C** to stop the server. No `npm install` is needed because the project has no external npm dependencies.

Serve the app over HTTP; opening `dist/index.html` directly will not load its JavaScript modules correctly.

## How the Analysis Works

Each shot has a scoring probability given by its xG. PitchLab builds a goal-count distribution for each team using Poisson-binomial dynamic programming, then combines the distributions to calculate win, draw, and loss probabilities.

This calculation is exact **under the assumption that shots are independent**. Rebounds and game-state effects can violate that assumption. The score, metrics, and probabilities reflect the currently selected shots, which may represent only part of a match.

Shots without supplied xG use an educational distance, angle, and body-part heuristic. Its coefficients are hand-selected, not trained or calibrated.

Extra-time shots and in-match penalties are included. Penalty shootouts are excluded. Both teams’ shots are displayed attacking toward the right-hand goal.

## Import and Export

Import a JSON array of up to **5,000 shots** in a file no larger than **2 MB**:

```json
[
  {
    "x": 96,
    "y": 35,
    "minute": 21,
    "team": "home",
    "player": "A. Morgan",
    "bodyPart": "foot",
    "goal": true,
    "xg": 0.35
  }
]
```

Coordinates use a 105 × 68 meter pitch, with every shot attacking toward `(105, 34)`. Required fields are `x`, `y`, `minute`, `team`, `player`, `bodyPart`, and `goal`. Teams must be `home` or `away`; body parts must be `foot`, `head`, or `other`; minutes must be between 0 and 130. Optional `xg` must be between 0 and 1.

Imported datasets use **Home/Away** team labels. Invalid imports preserve the current analysis, and **Reset filters** keeps the active dataset. **Export JSON** exports the entire active shot dataset, including shots hidden by filters. Imports are processed locally in the browser.

## Tests

Run `npm run build` for syntax checks and tests covering the probability calculations, match loading, and JSON round trips. GitHub Actions runs these checks on pushes and pull requests.

## Data Source

Data provided by [**StatsBomb Open Data**](https://github.com/hudl/open-data). The bundled snapshot contains Argentina vs. France on **18 December 2022**, match ID `3869685`, with approximately **2.76–2.27 xG**.

To rebuild the bundled snapshot from its pinned upstream revision:

```sh
npm run data:refresh
```

This command requires internet access. The generated snapshot records its source URL, revision, and retrieval timestamp. Match browsing uses the public catalog separately, so available matches can change as StatsBomb updates the dataset.

StatsBomb’s logo and [original data license](dist/statsbomb-license.pdf) are included. Keep the attribution and license when hosting or sharing the project. The data license applies separately from the application code.
