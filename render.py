"""Turns the board data into the plain files for LLMs (best.md, llms.txt). The page is the React app in src/."""
import html

LABS = ("google", "openai", "anthropic")
e = html.escape


def num(x):
    """Arena ratings are in the hundreds or thousands; agent scores are small decimals."""
    if x is None:
        return "n/a"
    return f"{x:,.0f}" if abs(x) >= 20 else f"{x:.3f}"


def lab_name(data, lab):
    return data["labs"][lab]["name"]


def verdict_text(data, t):
    if t["status"] != "ok":
        return "Not checked"
    if t["verdict"] == "clear":
        return "Clear lead"
    if t["verdict"] == "only_entry":
        return "Only one of the three labs is ranked"
    return "Too close to call with " + " and ".join(lab_name(data, x) for x in t["tied_with"])


def position_text(data, t):
    pos, top = t["all_labs_position"], t["all_labs_top"]
    if pos == 1:
        return "Also first among all labs on this board."
    return f"Number {pos} among all labs. The board leader is {top['model']} ({top['organization']})."


# ---------------------------------------------------------------- plain files

def markdown(data, site_url=""):
    s = data["summary"]
    out = [
        "# Model Board: which model is best for what",
        "",
        f"Last change: {data['updated_at']}. Checked every 12 hours. Republished only when a result changes.",
        "",
        "Scope: Google, OpenAI and Anthropic only.",
        f"Source: {data['source']['name']}, {data['source']['url']} ({data['source']['license']}).",
        "Scores are crowd preference votes on Arena, not verified accuracy.",
        "A tie means the confidence ranges of the labs' best models overlap.",
        "",
        "Clear leads: " + ", ".join(f"{lab_name(data, lab)} {s['clear_leads'][lab]}" for lab in LABS)
        + f". Too close to call: {s['ties']}. Only one of the three labs ranked: {s.get('only_entry', 0)}. Not checked: {s['unchecked']}.",
        "",
    ]
    for g in data["groups"]:
        rows = [t for t in data["tasks"] if t["group"] == g["id"]]
        if not rows:
            continue
        out += [f"## {g['label']}", "", "| Task | Best model | Lab | Score | Verdict | Other labs' best | Published |", "|---|---|---|---|---|---|---|"]
        for t in rows:
            if t["status"] != "ok":
                out.append(f"| {t['label']} | UNCHECKED | | | {t['reason']} | | |")
                continue
            w = t["winner"]
            others = "; ".join(
                f"{lab_name(data, lab)}: {t['labs'][lab]['model']} ({num(t['labs'][lab]['score'])})" if t["labs"][lab]
                else f"{lab_name(data, lab)}: no entry"
                for lab in LABS if lab != w["lab"])
            old = " (old data)" if t["source"]["stale"] else ""
            out.append(f"| {t['label']} | {w['model']} | {lab_name(data, w['lab'])} | {num(w['score'])} "
                       f"({num(w['ci_low'])} to {num(w['ci_high'])}) | {verdict_text(data, t)} | {others} | {t['source']['published']}{old} |")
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
        "> Which of Google (Gemini), OpenAI (ChatGPT) and Anthropic (Claude) has the best model for each task type: "
        "design, math, coding, writing, business, images, video, vision, search, agents and languages. "
        "Checked every 12 hours. Republished only when a result changes.",
        "",
        f"Last change: {data['updated_at']}",
        "",
        "## Data",
        "",
        f"- [best.json]({base}best.json): every task with the winner, each lab's best model, scores, confidence ranges, verdict and source.",
        f"- [best.md]({base}best.md): the same as Markdown tables.",
        f"- [status.json]({base}status.json): when the last 12-hour check ran, and whether it changed anything.",
        "",
        "## How to read it",
        "",
        "- tasks[].winner is the best model among the three labs only. all_labs_position says where it sits among every lab.",
        "- verdict 'tie' means another lab's best model overlaps the winner's confidence range. Say it is too close to call.",
        "- verdict 'only_entry' means only one of the three labs is on that board. It is not a win over the other two.",
        "- status 'unchecked' means the source could not be read. Do not report a winner for that task.",
        "- source.stale true means the board is more than 45 days old.",
        "- Scores are crowd preference votes from Arena (agent tasks: scores from real sessions). They are not accuracy tests.",
        "",
        "## Source",
        "",
        f"- [{data['source']['name']}]({data['source']['url']}) by Arena, {data['source']['license']}.",
        "",
    ])
