#!/usr/bin/env python3
"""Model Board builder.

Fetches the official Arena leaderboard dataset, works out which of Google,
OpenAI and Anthropic leads each task type, and writes the data files the site reads
(best.json, best.md, status.json, llms.txt). The page itself is the React app in src/,
built into docs/ by `npm run build`; it loads these files in the browser.

  python build.py                 fetch live, write docs/ only if rankings changed
  python build.py --force         write docs/ even if nothing changed
  python build.py --offline DIR   read <config>.parquet files from DIR (tests)

Exit 0 and prints CHANGED or NO_CHANGE. Exit 2 on a failed run; the existing
site is left untouched so a bad fetch can never publish an empty board.
"""
import argparse
import datetime as dt
import hashlib
import io
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

import render

ROOT = pathlib.Path(__file__).resolve().parent
DATASET = "lmarena-ai/leaderboard-dataset"
DATASET_URL = f"https://huggingface.co/datasets/{DATASET}"
INDEX_URL = f"https://huggingface.co/api/datasets/{DATASET}/parquet"
META_URL = f"https://huggingface.co/api/datasets/{DATASET}"
UA = "model-board-fetcher/1.0"
TOP_N = 3  # labs shown per task

# How a lab's id in the source is written out. Anything not listed is title-cased ("moonshot" -> "Moonshot").
# Only spelling and capitals are changed here; no id is expanded into a name the source does not give.
LAB_SPELLING = {"openai": "OpenAI", "xai": "xAI", "bytedance": "ByteDance", "deepseek": "DeepSeek", "minimax": "MiniMax",
                "ibm": "IBM", "nvidia": "NVIDIA", "bfl": "BFL", "allenai": "AllenAI", "stepfun": "StepFun", "openbmb": "OpenBMB",
                "opengvlab": "OpenGVLab", "hidream": "HiDream", "llava": "LLaVA"}


def lab_name(org):
    if not org:
        return "Unlisted lab"
    if org in LAB_SPELLING:
        return LAB_SPELLING[org]
    return " ".join("AI" if w.lower() == "ai" else (w if any(c.isupper() for c in w) else w.capitalize()) for w in org.replace("-", " ").split())

# Rules fixed before any outcome was looked at.
STALE_DAYS = 45        # a board older than this is flagged as old data
MIN_CATEGORY_ROWS = 5  # fewer ranked models than this is not a board
MIN_RESOLVED = 0.8     # below this share of resolved tasks the run fails
FORMAT_VERSION = "5"   # bump to force a rewrite of the data files after a format change


TRACKING_SINCE = "2026-11-29"  # first day the board was published; changes are logged from here


class BuildError(Exception):
    pass


def http_get(url, tries=4):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
        time.sleep(5 * (i + 1))
    raise BuildError(f"fetch failed after {tries} tries: {url}: {last}")


def read_parquet(blob):
    import pyarrow.parquet as pq
    return pq.read_table(io.BytesIO(blob)).to_pylist()


def load_boards(configs, run_dir, offline):
    """Return ({config: rows}, manifest). A config that fails is recorded, never silently empty."""
    boards, manifest = {}, {}
    index = None
    if not offline:
        index = json.loads(http_get(INDEX_URL))
    raw_dir = run_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    for cfg in configs:
        entry = {"config": cfg}
        try:
            if offline:
                path = pathlib.Path(offline) / f"{cfg}.parquet"
                entry["url"] = str(path)
                blob = path.read_bytes()
            else:
                files = (index.get(cfg) or {}).get("latest") or []
                if not files:
                    raise BuildError("config has no 'latest' split in the dataset index")
                entry["url"] = files[0]
                blob = b"".join(http_get(u) for u in files)
                (raw_dir / f"{cfg}.parquet").write_bytes(blob)
                time.sleep(0.5)
            entry["bytes"] = len(blob)
            entry["sha256"] = hashlib.sha256(blob).hexdigest()
            if not blob:
                raise BuildError("zero bytes fetched")
            rows = read_parquet(blob)
            entry["rows"] = len(rows)
            if not rows:
                raise BuildError("zero rows")
            boards[cfg] = rows
            entry["status"] = "ok"
        except Exception as e:  # recorded and surfaced per task, then gated below
            entry["status"] = "failed"
            entry["error"] = f"{type(e).__name__}: {e}"
        manifest[cfg] = entry
    return boards, manifest


def norm(row):
    """One shape for vote boards (rating) and the agent board (score)."""
    score = row.get("rating", row.get("score"))
    lo = row.get("rating_lower", row.get("score_ci_lower"))
    hi = row.get("rating_upper", row.get("score_ci_upper"))
    votes = row.get("vote_count", row.get("observation_count"))
    if score is None or lo is None or hi is None:
        return None
    return {
        "model": str(row.get("model_name") or "").strip(),
        "org": str(row.get("organization") or "").strip().lower(),
        "score": float(score),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "votes": int(votes) if votes is not None else None,
    }


def resolve_task(task, boards, manifest, today):
    out = {
        "id": task["id"], "label": task["label"], "group": task["group"], "what": task["what"],
        "status": "unchecked", "verdict": None, "winner": None, "tied_with": [],
        "gap_to_next": None, "next_high": None, "top": [], "also_in_range": [], "labs_ranked": None,
        "source": {"config": task["config"], "category": task["category"],
                   "published": None, "models_ranked": None, "stale": None},
        "reason": None,
    }
    rows = boards.get(task["config"])
    if rows is None:
        out["reason"] = "Source board could not be fetched: " + manifest.get(task["config"], {}).get("error", "unknown")
        return out
    cat = [r for r in rows if r.get("category") == task["category"]]
    if not cat:
        out["reason"] = "Category is missing from the source board."
        return out
    published = max(str(r.get("leaderboard_publish_date")) for r in cat)
    cat = [n for n in (norm(r) for r in cat if str(r.get("leaderboard_publish_date")) == published) if n and n["model"]]
    if len(cat) < MIN_CATEGORY_ROWS:
        out["reason"] = f"Only {len(cat)} usable rows on the source board."
        return out
    out["source"]["published"] = published
    out["source"]["models_ranked"] = len(cat)
    try:
        age = (today - dt.date.fromisoformat(published)).days
    except ValueError:
        out["reason"] = f"Unreadable publish date: {published!r}"
        return out
    out["source"]["stale"] = age > STALE_DAYS

    # Each lab is represented by its highest-scoring model. A row with no lab named stands on its own.
    best = {}
    for r in cat:
        key = r["org"] or "?" + r["model"]
        if key not in best or r["score"] > best[key]["score"]:
            best[key] = r
    ranked = sorted(best.values(), key=lambda r: -r["score"])
    entry = lambda r, rank: {"rank": rank, "lab": r["org"] or "unlisted", "lab_name": lab_name(r["org"]),
                             **{k: r[k] for k in ("model", "score", "ci_low", "ci_high", "votes")}}
    lead = ranked[0]
    out["labs_ranked"] = len(ranked)
    out["top"] = [entry(r, i + 1) for i, r in enumerate(ranked[:TOP_N])]
    out["winner"] = {k: v for k, v in out["top"][0].items() if k != "rank"}
    # Tie rule, over EVERY lab on the board: a lab is in range when its upper bound reaches the leader's lower bound.
    in_range = [(i + 1, r) for i, r in enumerate(ranked) if i > 0 and r["ci_high"] >= lead["ci_low"]]
    out["tied_with"] = [r["org"] or "unlisted" for _, r in in_range]
    out["also_in_range"] = [entry(r, rank) for rank, r in in_range if rank > TOP_N]
    if len(ranked) == 1:
        out["verdict"] = "only_entry"
    else:
        out["verdict"] = "tie" if in_range else "clear"
        out["gap_to_next"] = lead["score"] - ranked[1]["score"]
        out["next_high"] = max(r["ci_high"] for r in ranked[1:])
    out["status"] = "ok"
    return out


def fingerprint(tasks):
    blob = json.dumps({"v": FORMAT_VERSION, "tasks": tasks}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def diff_changes(old_tasks, new_tasks, when):
    old = {t["id"]: t for t in old_tasks}
    out = []
    for t in new_tasks:
        o = old.get(t["id"])
        if o is None:
            continue

        def key(x):
            w = x.get("winner") or {}
            return (x.get("status"), w.get("lab"), w.get("model"), x.get("verdict"))
        if key(o) != key(t):
            def brief(x):
                w = x.get("winner") or {}
                return {"status": x.get("status"), "lab": w.get("lab"), "model": w.get("model"), "verdict": x.get("verdict")}
            out.append({"date": when, "task": t["id"], "label": t["label"], "from": brief(o), "to": brief(t)})
    return out


def build(out_dir, offline=None, force=False, now=None, runs_dir=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    cfg = json.loads((ROOT / "tasks.json").read_text())
    run_id = now.strftime("%Y%m%dT%H%M%SZ") + "-" + hashlib.sha256(os.urandom(8)).hexdigest()[:6]
    run_dir = pathlib.Path(runs_dir or ROOT / "runs") / run_id
    run_dir.mkdir(parents=True, exist_ok=False)  # a run never reuses another run's folder

    known = {t["id"] for t in cfg["tasks"]}
    for it in cfg.get("audiences", []):
        missing = [x for x in it["tasks"] if x not in known]
        if missing:
            raise BuildError(f"tasks.json: user type '{it['label']}' names unknown task(s) {missing}")
    configs = sorted({t["config"] for t in cfg["tasks"]})
    boards, manifest = load_boards(configs, run_dir, offline)
    tasks = [resolve_task(t, boards, manifest, now.date()) for t in cfg["tasks"]]

    ok = [t for t in tasks if t["status"] == "ok"]
    gate = {
        "run_id": run_id,
        "configs_ok": sum(1 for m in manifest.values() if m["status"] == "ok"),
        "configs_total": len(configs),
        "bytes_fetched": sum(m.get("bytes", 0) for m in manifest.values()),
        "tasks_ok": len(ok), "tasks_total": len(tasks),
        "labs_seen": sorted({e["lab"] for t in ok for e in t["top"]}),
    }
    (run_dir / "manifest.json").write_text(json.dumps({"gate": gate, "sources": manifest}, indent=2))
    problems = []
    if gate["bytes_fetched"] == 0:
        problems.append("zero bytes fetched")
    if len(ok) < MIN_RESOLVED * len(tasks):
        problems.append(f"only {len(ok)}/{len(tasks)} tasks resolved")
    if len(gate["labs_seen"]) < TOP_N:
        problems.append(f"only {len(gate['labs_seen'])} lab(s) seen across all tasks: {gate['labs_seen']}")
    if problems:
        raise BuildError("; ".join(problems) + f" (see {run_dir / 'manifest.json'})")

    out_dir = pathlib.Path(out_dir)
    prev = None
    if (out_dir / "best.json").exists():
        prev = json.loads((out_dir / "best.json").read_text())
    fp = fingerprint(tasks)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)

    def write_status(result, updated_at):
        """Written on every run that passed the gates, so the page can say when the board was last checked."""
        (out_dir / "status.json").write_text(json.dumps({
            "checked_at": stamp, "result": result, "fingerprint": fp, "updated_at": updated_at,
            "tasks_ok": len(ok), "tasks_total": len(tasks), "run_id": run_id}, indent=1) + "\n", encoding="utf-8")

    if prev and prev.get("fingerprint") == fp and not force:
        write_status("NO_CHANGE", prev.get("updated_at"))
        return {"result": "NO_CHANGE", "run_id": run_id, "gate": gate, "fingerprint": fp}

    meta = {}
    if not offline:
        try:
            m = json.loads(http_get(META_URL))
            meta = {"dataset_last_modified": m.get("lastModified"), "dataset_revision": m.get("sha")}
        except Exception as e:
            meta = {"dataset_meta_error": str(e)}

    changes = (prev or {}).get("changes", [])
    if prev:
        changes = (diff_changes(prev.get("tasks", []), tasks, stamp) + changes)[:200]
    # A board with a single lab on it is not a lead over anyone; it is counted on its own.
    leads = {}
    for t in ok:
        if t["verdict"] == "clear":
            leads[t["winner"]["lab"]] = leads.get(t["winner"]["lab"], 0) + 1
    labs = {}
    for t in ok:
        for e_ in t["top"] + t["also_in_range"]:
            labs.setdefault(e_["lab"], {"name": e_["lab_name"], "top3": 0})
        for e_ in t["top"]:
            labs[e_["lab"]]["top3"] += 1
    data = {
        "name": "Model Board",
        "schema": 2,
        "updated_at": stamp,
        "tracking_since": (prev or {}).get("tracking_since") or TRACKING_SINCE,
        "run_id": run_id,
        "fingerprint": fp,
        "scope": "Every lab on each Arena board is considered, each by its highest-scoring model. "
                 "tasks[].top holds the three highest labs; also_in_range holds lower-ranked labs whose range still reaches the leader.",
        "method": {
            "winner": "For each task, each lab's highest-scoring model on the source board is taken. The lab with the highest score is the leader; top lists the three highest.",
            "tie": "verdict is 'tie' when any other lab's best model has an upper confidence bound at or above the leader's lower bound; tied_with lists every such lab, including ones outside the top three.",
            "stale": f"source.stale is true when the board was published more than {STALE_DAYS} days before the run.",
            "refresh": "Checked every 12 hours. Republished only when a result changes.",
            "caution": "Arena scores are crowd preference votes (agent tasks: scores from real sessions). They show which answers people prefer, not verified accuracy.",
        },
        "source": {
            "name": "Arena Leaderboard Dataset", "publisher": "Arena (arena.ai)",
            "url": DATASET_URL, "leaderboard_url": "https://arena.ai/leaderboard",
            "license": "CC BY 4.0", **meta,
        },
        "labs": labs,
        "groups": cfg["groups"],
        "audiences": cfg.get("audiences", []),
        "summary": {"clear_leads": leads,
                    "ties": sum(1 for t in ok if t["verdict"] == "tie"),
                    "only_entry": sum(1 for t in ok if t["verdict"] == "only_entry"),
                    "unchecked": len(tasks) - len(ok), "tasks": len(tasks)},
        "tasks": tasks,
        "changes": changes,
    }
    site_url = os.environ.get("SITE_URL", "").rstrip("/")
    files = {
        "best.json": json.dumps(data, indent=1, ensure_ascii=False) + "\n",
        "best.md": render.markdown(data, site_url),
        "llms.txt": render.llms_txt(data, site_url),
        "robots.txt": "User-agent: *\nAllow: /\n",
    }
    for name, text in files.items():
        tmp = out_dir / (name + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out_dir / name)
    write_status("CHANGED", stamp)
    return {"result": "CHANGED", "run_id": run_id, "gate": gate, "fingerprint": fp,
            "changes": len(changes)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs"))
    ap.add_argument("--offline")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    try:
        res = build(a.out, offline=a.offline, force=a.force)
    except BuildError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 2
    print(json.dumps(res, indent=1))
    print(res["result"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
