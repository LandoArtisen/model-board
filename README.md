# Model Board

Which AI labs have the best model for each task type: the top three on every board, whoever they are. Live at https://models.areost.com

## Two parts

1. **Data pipeline (Python).** `build.py` reads the official [Arena Leaderboard Dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) (CC BY 4.0) and writes the data files into `docs/`:
   `best.json`, `best.md`, `status.json`, `llms.txt`. A GitHub Action runs it at 05:17 and 17:17 UTC.
2. **Page (React + Tailwind, Vite).** The app in `src/` loads `/best.json` and `/status.json` in the browser. There is no sample data.
   `npm run build` builds it into `docs/` next to the data files and never empties that folder.

GitHub Pages serves `docs/` on the custom domain (`docs/CNAME`). The built app is committed.

## Run

    # data
    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python build.py                       # prints CHANGED or NO_CHANGE; exit 2 on a failed fetch
    .venv/bin/python tests/test_build.py runs/<run id>/raw

    # page
    npm install
    npm run dev        # http://localhost:3000, data served from docs/
    npm run lint && npm test && npm run build

After a page change: run the build and commit `docs/index.html` and `docs/assets/`.

## Rules (set before any result was looked at)

- Every lab on an Arena board is ranked by its best model. The page shows the top three.
- Leader = the lab with the highest score.
- Too close to call = any other lab's upper bound reaches the leader's lower bound, including labs ranked fourth or lower.
- One lab only = no other lab is on that board; not counted as a win.
- Old data = board published more than 45 days before the run.
- A task whose board cannot be read is listed as not checked, never dropped.
- A run fails, and the data stays as it was, if nothing was fetched, fewer than 80% of tasks resolved, or fewer than three labs are seen.

The page works out each result from the ranges itself. `npm test` proves it reaches the same verdict as the pipeline on every live task.

## Files

- `tasks.json` task list, groups and user types (`audiences`, shown as the role filter).
- `build.py`, `render.py` fetch, rules, change detection, Markdown and llms.txt.
- `src/data/models.ts` types and the adapter from `best.json`. `src/utils/modelBoard.ts` outcome, scale, filter and summary logic.
- `src/components/` ModelCard, IntervalPlot, EvidencePanel. `src/App.tsx` layout, Lab Lens and filters.
- `.github/workflows/update.yml` 12-hour data run. `.github/workflows/app.yml` build check for the page.

## Moving to Cloudflare Pages (not set up)

Build command `npm run build`, output directory `docs`. The data Action would keep committing to `docs/`, and each commit would trigger a Cloudflare build.

## License

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

The Arena scores in `docs/` are not covered by it. They come from the [Arena Leaderboard Dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) and stay under its own license, CC BY 4.0.
