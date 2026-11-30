"""Checks for the builder. Run: .venv/bin/python tests/test_build.py <dir with raw .parquet files from a real run>

Each check names what it proves. The controls plant a known change and require the builder to react to it.
"""
import datetime as dt
import json
import pathlib
import shutil
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

RAW = pathlib.Path(sys.argv[1])
TODAY = dt.date(2026, 11, 28)
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f" :: {detail}" if detail else ""))


def row(model, org, rating, lo, hi, cat="math", date="2026-11-22"):
    return {"model_name": model, "organization": org, "rating": rating, "rating_lower": lo, "rating_upper": hi,
            "vote_count": 1000, "rank": 1, "category": cat, "leaderboard_publish_date": date}


TASK = {"id": "math", "label": "Math", "group": "math", "what": "", "config": "c", "category": "math"}
FILL = [row(f"other-{i}", "meta", 1000 + i, 990 + i, 1010 + i) for i in range(6)]


def resolve(rows, today=TODAY):
    return build.resolve_task(TASK, {"c": rows}, {}, today)


# --- rule checks on planted rows
t = resolve(FILL + [row("G", "google", 1500, 1490, 1510), row("O", "openai", 1400, 1390, 1410), row("A", "anthropic", 1450, 1440, 1460)])
check("clear lead is found", t["winner"]["model"] == "G" and t["verdict"] == "clear" and t["tied_with"] == [], str(t["verdict"]))

t = resolve(FILL + [row("G", "google", 1500, 1490, 1510), row("O", "openai", 1400, 1390, 1410), row("A", "anthropic", 1495, 1485, 1505)])
check("overlapping ranges give a tie", t["verdict"] == "tie" and t["tied_with"] == ["anthropic"], str(t["tied_with"]))

t = resolve(FILL + [row("G", "google", 1500, 1490, 1510), row("O", "openai", 1600, 1590, 1610), row("A", "anthropic", 1450, 1440, 1460)])
check("CONTROL planted higher score flips the winner", t["winner"]["lab"] == "openai" and t["winner"]["model"] == "O")

t = resolve(FILL + [row("G-old", "google", 1500, 1490, 1510), row("G-new", "google", 1520, 1510, 1530), row("O", "openai", 1400, 1390, 1410)])
check("a lab's best model is its highest score", t["labs"]["google"]["model"] == "G-new")

t = resolve(FILL + [row("X", "xai", 1700, 1690, 1710), row("G", "google", 1500, 1490, 1510), row("O", "openai", 1400, 1390, 1410)])
check("another lab on top is reported, not hidden", t["all_labs_position"] == 2 and t["all_labs_top"]["model"] == "X")

t = resolve(FILL + [row("G", "google", 1500, 1490, 1510)])
check("one lab only gives only_entry, not a win over absent labs", t["verdict"] == "only_entry" and t["labs"]["openai"] is None)

t = resolve([row("G", "google", 1500, 1490, 1510, cat="other")] + FILL)
check("no entry from the three labs is UNCHECKED", t["status"] == "unchecked" and t["winner"] is None, t["reason"])

t = build.resolve_task({**TASK, "category": "gone"}, {"c": FILL}, {}, TODAY)
check("missing category is UNCHECKED", t["status"] == "unchecked", t["reason"])

t = build.resolve_task(TASK, {}, {"c": {"error": "HTTPError 503"}}, TODAY)
check("unfetched board is UNCHECKED with the error", t["status"] == "unchecked" and "503" in t["reason"], t["reason"])

t = resolve(FILL + [row("G", "google", 1500, 1490, 1510), row("O", "openai", 1400, 1390, 1410)], today=dt.date(2027, 2, 1))
check("old board is flagged stale", t["source"]["stale"] is True)

old = [row("G-jan", "google", 1900, 1890, 1910, date="2026-01-09")]
t = resolve(FILL + old + [row("G", "google", 1500, 1490, 1510), row("O", "openai", 1400, 1390, 1410)])
check("rows from an older publish date are ignored", t["winner"]["model"] == "G" and t["source"]["published"] == "2026-11-22")

t = resolve(FILL + [{"model_name": "Ag", "organization": "Anthropic ", "score": 0.3, "score_ci_lower": 0.28, "score_ci_upper": 0.32,
                     "observation_count": 50, "rank": 1, "category": "math", "leaderboard_publish_date": "2026-11-22"}])
check("agent-board columns and mixed-case lab names are read", t["status"] == "ok" and t["winner"]["lab"] == "anthropic")

# --- whole-build checks on real data, offline
tmp = pathlib.Path(tempfile.mkdtemp(prefix="mb-test-"))
try:
    out, runs = tmp / "site", tmp / "runs"
    r1 = build.build(out, offline=RAW, runs_dir=runs)
    data = json.loads((out / "best.json").read_text())
    check("real data builds", r1["result"] == "CHANGED" and r1["gate"]["tasks_ok"] == r1["gate"]["tasks_total"], json.dumps(r1["gate"]))
    page = (out / "index.html").read_text()
    md = (out / "best.md").read_text()
    missing = [t["id"] for t in data["tasks"] if t["status"] == "ok" and (t["winner"]["model"] not in md or f'id="{t["id"]}"' not in page)]
    check("every task's winner is in the page and the Markdown", not missing, f"{len(data['tasks'])} tasks, missing {missing}")

    snap = lambda: {p.name: p.stat().st_mtime_ns for p in out.iterdir() if p.name != "status.json"}
    before = snap()
    r2 = build.build(out, offline=RAW, runs_dir=runs)
    st = json.loads((out / "status.json").read_text())
    check("same data again rewrites nothing but the check stamp",
          r2["result"] == "NO_CHANGE" and before == snap() and r2["run_id"] != r1["run_id"] and st["result"] == "NO_CHANGE" and st["run_id"] == r2["run_id"], st["result"])
    states = {s: page.count(f'data-state="{s}" data-lab=') for s in ("clear", "tie", "only", "unchecked")}
    want = {"clear": sum(1 for t in data["tasks"] if t.get("verdict") == "clear"), "tie": sum(1 for t in data["tasks"] if t.get("verdict") == "tie"),
            "only": sum(1 for t in data["tasks"] if t.get("verdict") == "only_entry"), "unchecked": sum(1 for t in data["tasks"] if t["status"] != "ok")}
    check("page rows carry the same result states as the data", states == want, f"{states}")
    ties = [t for t in data["tasks"] if t.get("verdict") == "tie"]
    import re as _re
    bad = [t["id"] for t in ties if not _re.search(r'<details class="row s-tie" id="' + t["id"] + r'"[^>]*><summary>.*?</summary>', page, _re.S)
           or "<b>" in _re.search(r'id="' + t["id"] + r'"[^>]*><summary>(.*?)</summary>', page, _re.S).group(1)]
    check("a too-close row never puts one model in bold", not bad and len(ties) > 0, f"{len(ties)} tie rows, offenders {bad}")

    # CONTROL: plant a new top OpenAI model in math; the site must change and log it
    raw2 = tmp / "raw2"
    shutil.copytree(RAW, raw2)
    rows = pq.read_table(raw2 / "text_style_control.parquet").to_pylist()
    date = max(r["leaderboard_publish_date"] for r in rows if r["category"] == "math")
    rows.append({**next(r for r in rows if r["category"] == "math"), "model_name": "PLANTED-CONTROL", "organization": "openai",
                 "rating": 9999.0, "rating_lower": 9990.0, "rating_upper": 10008.0, "leaderboard_publish_date": date})
    pq.write_table(pa.Table.from_pylist(rows), raw2 / "text_style_control.parquet")
    r3 = build.build(out, offline=raw2, runs_dir=runs)
    d3 = json.loads((out / "best.json").read_text())
    m = next(t for t in d3["tasks"] if t["id"] == "math")
    logged = [c for c in d3["changes"] if c["task"] == "math" and c["to"]["model"] == "PLANTED-CONTROL"]
    check("CONTROL planted model changes the site and is logged", r3["result"] == "CHANGED" and m["winner"]["model"] == "PLANTED-CONTROL" and len(logged) == 1,
          f"math winner now {m['winner']['model']}, {len(d3['changes'])} change(s) logged")

    # CONTROL: a broken source must fail loudly and leave the site as it was
    empty = tmp / "empty"
    empty.mkdir()
    before = {p.name: p.read_bytes() for p in out.iterdir()}
    try:
        build.build(out, offline=empty, runs_dir=runs)
        failed = False
    except build.BuildError as ex:
        failed, msg = True, str(ex)
    check("CONTROL unreadable source fails the run and leaves the site untouched",
          failed and before == {p.name: p.read_bytes() for p in out.iterdir()}, msg[:90] if failed else "did not fail")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

bad = [n for n, ok, _ in results if not ok]
print(f"\n{len(results) - len(bad)} of {len(results)} checks passed" + (f"; FAILED: {bad}" if bad else ""))
sys.exit(1 if bad else 0)
