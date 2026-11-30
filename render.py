"""Turns the board data into the plain files for LLMs (best.md, llms.txt). The page is the React app in src/."""
import html

e = html.escape


def num(x):
    """Arena ratings are in the hundreds or thousands; agent scores are small decimals."""
    if x is None:
        return "n/a"
    return f"{x:,.0f}" if abs(x) >= 20 else f"{x:.3f}"


def verdict_text(data, t):
    if t["status"] != "ok":
        return "Not checked"
    if t["verdict"] == "clear":
        return "Clear lead"
    if t["verdict"] == "only_entry":
        return "Only one lab is ranked"
    n = len(t["tied_with"])
    return f"Too close to call ({n} other lab{'' if n == 1 else 's'} within range)"


# ---------------------------------------------------------------- plain files

def markdown(data, site_url=""):
    s = data["summary"]
    cell = lambda x: f"{x['lab_name']}: {x['model']}, {num(x['score'])} ({num(x['ci_low'])} to {num(x['ci_high'])})"
    leads = sorted(s["clear_leads"].items(), key=lambda kv: (-kv[1], kv[0]))
    out = [
        "# Model Board: which model is best for what",
        "",
        f"Last change: {data['updated_at']}. Checked every 12 hours. Republished only when a result changes.",
        "",
        "Scope: every lab on each Arena board, each by its highest-scoring model. The three highest are shown per task.",
        f"Source: {data['source']['name']}, {data['source']['url']} ({data['source']['license']}).",
        "Scores are crowd preference votes on Arena, not verified accuracy.",
        "A tie means another lab's confidence range reaches the leader's range.",
        "",
        "Clear leads: " + (", ".join(f"{data['labs'][lab]['name']} {n}" for lab, n in leads) or "none")
        + f". Too close to call: {s['ties']}. Only one lab ranked: {s.get('only_entry', 0)}. Not checked: {s['unchecked']}.",
        "",
    ]
    for g in data["groups"]:
        rows = [t for t in data["tasks"] if t["group"] == g["id"]]
        if not rows:
            continue
        out += [f"## {g['label']}", "", "| Task | Verdict | 1st | 2nd | 3rd | Also within range | Labs ranked | Published |", "|---|---|---|---|---|---|---|---|"]
        for t in rows:
            if t["status"] != "ok":
                out.append(f"| {t['label']} | UNCHECKED: {t['reason']} | | | | | | |")
                continue
            top = [cell(x) for x in t["top"]] + [""] * (3 - len(t["top"]))
            also = ", ".join(x["lab_name"] for x in t["also_in_range"]) or "none"
            old = " (old data)" if t["source"]["stale"] else ""
            out.append(f"| {t['label']} | {verdict_text(data, t)} | {top[0]} | {top[1]} | {top[2]} | {also} | {t['labs_ranked']} | {t['source']['published']}{old} |")
        out.append("")
    if data["changes"]:
        out += ["## Recent changes", ""]
        for c in data["changes"][:20]:
            out.append(f"- {c['date'][:10]}: {c['label']}: {c['from'].get('model')} ({c['from'].get('verdict')}) "
                       f"-> {c['to'].get('model')} ({c['to'].get('verdict')})")
        out.append("")
    return "\n".join(out)


def llms_txt(data, site_url=""):
    base = site_url + "/" if site_url else ""
    return "\n".join([
        "# Model Board",
        "",
        "> Which AI labs have the best model for each task type, with the top three on every board: "
        "design, math, coding, writing, business, images, video, vision, search, agents and languages. "
        "Checked every 12 hours. Republished only when a result changes.",
        "",
        f"Last change: {data['updated_at']}",
        "",
        "## Data",
        "",
        f"- [best.json]({base}best.json): every task with its top three labs, each lab's best model, scores, confidence ranges, verdict and source.",
        f"- [best.md]({base}best.md): the same as Markdown tables.",
        f"- [status.json]({base}status.json): when the last 12-hour check ran, and whether it changed anything.",
        "",
        "## How to read it",
        "",
        "- tasks[].top lists the three highest-scoring labs on that board, each by its best model. tasks[].winner is the first of them.",
        "- Every lab on the board is considered, not a fixed set. labs_ranked says how many there were.",
        "- verdict 'tie' means another lab's best model overlaps the leader's confidence range. Say it is too close to call.",
        "- also_in_range lists labs ranked fourth or lower that still overlap the leader. A tie can involve more than three labs.",
        "- verdict 'only_entry' means only one lab is on that board. It is not a win over anyone.",
        "- status 'unchecked' means the source could not be read. Do not report a winner for that task.",
        "- source.stale true means the board is more than 45 days old.",
        "- Scores are crowd preference votes from Arena (agent tasks: scores from real sessions). They are not accuracy tests.",
        "",
        "## Source",
        "",
        f"- [{data['source']['name']}]({data['source']['url']}) by Arena, {data['source']['license']}.",
        "",
    ])
