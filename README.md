# Model Board

Which of Google, OpenAI and Anthropic has the best model for each task type.

- **Page for people:** `docs/index.html`
- **For LLMs and scripts:** `docs/best.json`, `docs/best.md`, `docs/status.json` (last check), `docs/llms.txt`
- **Source:** the official [Arena Leaderboard Dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) (CC BY 4.0)

## Run

    python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
    .venv/bin/python build.py            # prints CHANGED or NO_CHANGE; exit 2 on a failed fetch
    .venv/bin/python tests/test_build.py runs/<run id>/raw

## Rules (set before any result was looked at)

- Winner = the lab whose best model has the highest score on that Arena board.
- Tie = another lab's upper bound reaches the winner's lower bound.
- Old data = board published more than 45 days before the run.
- A task whose board or category cannot be read is shown as "Not checked", never dropped.
- A run fails, and the site stays as it was, if nothing was fetched, fewer than 80% of tasks resolved, or a lab is missing everywhere.

## Files

- `tasks.json` task list: label, Arena board (`config`) and `category`.
- `build.py` fetch, rules, change detection. `render.py` page, Markdown, llms.txt.
- `runs/<run id>/` raw files and `manifest.json` for each run (not committed).
- `.github/workflows/update.yml` runs every 12 hours and commits `docs/` only when it changed.
