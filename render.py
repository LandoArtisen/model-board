"""Turns the board data into the page for people and the plain files for LLMs."""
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
        + f". Too close to call: {s['ties']}. Not checked: {s['unchecked']}.",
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
        "",
        "## How to read it",
        "",
        "- tasks[].winner is the best model among the three labs only. all_labs_position says where it sits among every lab.",
        "- verdict 'tie' means another lab's best model overlaps the winner's confidence range. Say it is too close to call.",
        "- status 'unchecked' means the source could not be read. Do not report a winner for that task.",
        "- source.stale true means the board is more than 45 days old.",
        "- Scores are crowd preference votes from Arena (agent tasks: scores from real sessions). They are not accuracy tests.",
        "",
        "## Source",
        "",
        f"- [{data['source']['name']}]({data['source']['url']}) by Arena, {data['source']['license']}.",
        "",
    ])


# ---------------------------------------------------------------- the page

CSS = """
/* Layout: one reading column of task rows. Each row: the task, the answer, then the three labs on one shared scale. */
:root {
  --bg: #f2f4f8; --surface: #ffffff; --ink: #141a2b; --muted: #566076; --line: #d5dbe6; --accent: #2b3cb8;
  --google: #1f5fc4; --openai: #0b7f69; --anthropic: #b84a22;
  --ok: #17703f; --warn: #8a5a00; --off: #6b7280;
  --display: "Bricolage Grotesque", "Avenir Next", "Segoe UI", sans-serif;
  --body: "IBM Plex Sans", "Segoe UI", Helvetica, Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #0e121b; --surface: #161b27; --ink: #e9ecf3; --muted: #9ba5ba; --line: #2a3243; --accent: #96a2ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #8b93a5; color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #0e121b; --surface: #161b27; --ink: #e9ecf3; --muted: #9ba5ba; --line: #2a3243; --accent: #96a2ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #8b93a5; color-scheme: dark }
* { box-sizing: border-box }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--body); font-size: 16px; line-height: 1.55 }
.wrap { max-width: 1080px; margin: 0 auto; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)) }
a { color: var(--accent) }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px }
header.top { padding-block: 2.5rem 1.5rem }
.eyebrow { font-family: var(--mono); font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; color: var(--muted); margin: 0 0 .5rem }
h1 { font-family: var(--display); font-size: clamp(2rem, 5vw, 3.1rem); line-height: 1.08; margin: 0 0 .75rem; text-wrap: balance; letter-spacing: -.01em }
.lede { max-width: 62ch; margin: 0 0 1.25rem; color: var(--muted); font-size: 1.05rem }
.facts { display: flex; flex-wrap: wrap; gap: .35rem 1.5rem; margin: 0 0 1.5rem; font-size: .9rem; color: var(--muted) }
.facts b { color: var(--ink); font-weight: 600 }
.tally { display: flex; flex-wrap: wrap; gap: 0; border-block: 1px solid var(--line) }
.tally div { flex: 1 1 9rem; padding: .9rem 1rem .8rem 0; min-width: 0 }
.tally .n { font-family: var(--display); font-size: 2.2rem; line-height: 1; font-variant-numeric: tabular-nums; display: block }
.tally .l { font-size: .85rem; color: var(--muted) }
.n.google, .who.google { color: var(--google) } .n.openai, .who.openai { color: var(--openai) } .n.anthropic, .who.anthropic { color: var(--anthropic) }
.controls { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 5; background: var(--bg); padding-block: .75rem; border-bottom: 1px solid var(--line) }
.controls .wrap { display: flex; flex-wrap: wrap; gap: .5rem; align-items: center }
#q { flex: 1 1 14rem; min-width: 0; font: inherit; padding: .5rem .75rem; border: 1px solid var(--line); border-radius: 8px; background: var(--surface); color: var(--ink) }
.chips { display: flex; flex-wrap: wrap; gap: .35rem }
.chips button { font: inherit; font-size: .9rem; padding: .4rem .75rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink); cursor: pointer }
.chips button[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink) }
#count { font-size: .85rem; color: var(--muted); font-family: var(--mono) }
main { padding-block: 1rem 3rem }
section.group { margin-top: 2rem }
h2 { font-family: var(--display); font-size: 1.35rem; margin: 0 0 .5rem; letter-spacing: -.005em }
.row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.15fr) minmax(0, 1.7fr); gap: .5rem 1.5rem; padding-block: 1rem; border-top: 1px solid var(--line); align-items: start }
.row h3 { font-size: 1.05rem; margin: 0; font-weight: 600 }
.what, .src { margin: .2rem 0 0; font-size: .85rem; color: var(--muted) }
.src { font-family: var(--mono); font-size: .75rem; overflow-wrap: anywhere }
.who { font-family: var(--mono); font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; font-weight: 600 }
.model { display: block; font-family: var(--display); font-size: 1.3rem; line-height: 1.2; margin: .1rem 0 .4rem; overflow-wrap: anywhere }
.pill { display: inline-block; font-size: .8rem; padding: .15rem .6rem; border-radius: 999px; border: 1px solid currentColor; margin: 0 .3rem .3rem 0 }
.pill.clear { color: var(--ok) } .pill.tie { color: var(--warn) } .pill.off, .pill.only_entry { color: var(--off) } .pill.old { color: var(--warn); border-style: dashed }
.pos { margin: .2rem 0 0; font-size: .85rem; color: var(--muted) }
ul.labs { list-style: none; margin: 0; padding: 0; display: grid; gap: .45rem }
ul.labs li { display: grid; grid-template-columns: 5.6rem minmax(0, 1fr) 96px 3.6rem; gap: .6rem; align-items: center; font-size: .9rem }
ul.labs .m { overflow-wrap: anywhere } ul.labs .none { color: var(--muted) }
ul.labs .s { font-family: var(--mono); font-variant-numeric: tabular-nums; text-align: right }
svg.range { width: 96px; height: 14px; display: block }
svg.range line.bar { stroke-width: 3; stroke-linecap: round } svg.range line.ref { stroke: var(--muted); stroke-width: 1; stroke-dasharray: 2 2 }
.google line.bar { stroke: var(--google) } .google circle { fill: var(--google) }
.openai line.bar { stroke: var(--openai) } .openai circle { fill: var(--openai) }
.anthropic line.bar { stroke: var(--anthropic) } .anthropic circle { fill: var(--anthropic) }
.about { border-top: 1px solid var(--line); padding-block: 2rem 3rem }
.about .cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1.5rem 2.5rem }
.about ul { margin: .25rem 0 0; padding-left: 1.1rem } .about li { margin-bottom: .35rem; max-width: 60ch }
code { font-family: var(--mono); font-size: .9em }
.empty { padding: 2rem 0; color: var(--muted) }
@media (max-width: 860px) { .row { grid-template-columns: minmax(0, 1fr) } ul.labs li { grid-template-columns: 5.2rem minmax(0, 1fr) 3.6rem } ul.labs li svg { display: none } }
"""

JS = """
(function () {
  var q = document.getElementById('q'), rows = [].slice.call(document.querySelectorAll('.row')), lab = 'all';
  var chips = [].slice.call(document.querySelectorAll('.chips button')), count = document.getElementById('count');
  function paint() {
    var text = q.value.trim().toLowerCase(), shown = 0;
    rows.forEach(function (r) {
      var ok = (lab === 'all' || r.dataset.pick === lab) && (!text || r.dataset.text.indexOf(text) !== -1);
      r.hidden = !ok; if (ok) shown++;
    });
    [].forEach.call(document.querySelectorAll('section.group'), function (s) { s.hidden = !s.querySelector('.row:not([hidden])'); });
    document.getElementById('none').hidden = shown !== 0;
    count.textContent = shown + ' of ' + rows.length + ' tasks';
  }
  q.addEventListener('input', paint);
  chips.forEach(function (b) { b.addEventListener('click', function () {
    lab = b.dataset.lab; chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c === b)); }); paint(); }); });
  paint();
})();
"""


def range_svg(t, lab):
    """Each lab's confidence range on one scale per task. The dashed line is the winner's lower bound."""
    labs = [v for v in t["labs"].values() if v]
    lo, hi = min(v["ci_low"] for v in labs), max(v["ci_high"] for v in labs)
    span = (hi - lo) or 1.0
    x = lambda v: 5 + 86 * (v - lo) / span
    v = t["labs"][lab]
    ref = x(t["winner"]["ci_low"])
    return (f'<svg class="range" viewBox="0 0 96 14" aria-hidden="true">'
            f'<line class="ref" x1="{ref:.1f}" y1="0" x2="{ref:.1f}" y2="14" fill="none"/>'
            f'<line class="bar" x1="{x(v["ci_low"]):.1f}" y1="7" x2="{x(v["ci_high"]):.1f}" y2="7" fill="none"/>'
            f'<circle cx="{x(v["score"]):.1f}" cy="7" r="3.6"/></svg>')


def row_html(data, t):
    src = t["source"]
    src_line = f"Arena · {e(src['config'])} / {e(src['category'])}"
    if t["status"] != "ok":
        return (f'<article class="row" id="{e(t["id"])}" data-pick="unchecked" data-text="{e((t["label"] + " " + t["what"]).lower())}">'
                f'<div><h3>{e(t["label"])}</h3><p class="what">{e(t["what"])}</p><p class="src">{src_line}</p></div>'
                f'<div><span class="pill off">Not checked</span><p class="pos">{e(t["reason"] or "")}</p></div><div></div></article>')
    w = t["winner"]
    pick = "tie" if t["verdict"] == "tie" else w["lab"]
    order = sorted((lab for lab in LABS if t["labs"][lab]), key=lambda lab: -t["labs"][lab]["score"]) + [lab for lab in LABS if not t["labs"][lab]]
    items = []
    for lab in order:
        v = t["labs"][lab]
        if v:
            items.append(f'<li class="{lab}"><span class="who {lab}">{e(lab_name(data, lab))}</span><span class="m">{e(v["model"])}</span>'
                         f'{range_svg(t, lab)}<span class="s" title="Range {num(v["ci_low"])} to {num(v["ci_high"])}">{num(v["score"])}</span></li>')
        else:
            items.append(f'<li class="{lab}"><span class="who {lab}">{e(lab_name(data, lab))}</span><span class="m none">No entry on this board</span><span></span><span class="s"></span></li>')
    text = " ".join([t["label"], t["what"], w["model"], lab_name(data, w["lab"]), src["category"]] + [t["labs"][lab]["model"] for lab in LABS if t["labs"][lab]]).lower()
    old = '<span class="pill old">Old data</span>' if src["stale"] else ""
    lead = "Narrowly ahead" if t["verdict"] == "tie" else "Best of the three"
    return (f'<article class="row" id="{e(t["id"])}" data-pick="{pick}" data-text="{e(text)}">'
            f'<div><h3>{e(t["label"])}</h3><p class="what">{e(t["what"])}</p>'
            f'<p class="src">{src_line} · published {e(src["published"])} · {src["models_ranked"]} models ranked</p></div>'
            f'<div><span class="who {w["lab"]}">{e(lab_name(data, w["lab"]))} · {lead}</span><strong class="model">{e(w["model"])}</strong>'
            f'<span class="pill {t["verdict"]}">{e(verdict_text(data, t))}</span>{old}<p class="pos">{e(position_text(data, t))}</p></div>'
            f'<ul class="labs">{"".join(items)}</ul></article>')


def page(data, full=True):
    s = data["summary"]
    ok = [t for t in data["tasks"] if t["status"] == "ok"]
    dates = sorted({t["source"]["published"] for t in ok})
    pub = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
    tally = "".join(f'<div><span class="n {lab}">{s["clear_leads"][lab]}</span><span class="l">{e(lab_name(data, lab))} leads clearly</span></div>' for lab in LABS)
    tally += f'<div><span class="n">{s["ties"]}</span><span class="l">too close to call</span></div>'
    if s["unchecked"]:
        tally += f'<div><span class="n">{s["unchecked"]}</span><span class="l">not checked</span></div>'
    groups = []
    for g in data["groups"]:
        rows = [t for t in data["tasks"] if t["group"] == g["id"]]
        if rows:
            groups.append(f'<section class="group" id="group-{e(g["id"])}"><h2>{e(g["label"])}</h2>{"".join(row_html(data, t) for t in rows)}</section>')
    link = (lambda f: f'<a href="{f}"><code>/{f}</code></a>') if full else (lambda f: f'<code>/{f}</code>')
    changes = ""
    if data["changes"]:
        li = "".join(f'<li>{e(c["date"][:10])}: {e(c["label"])}: {e(str(c["from"].get("model")))} → {e(str(c["to"].get("model")))}</li>' for c in data["changes"][:8])
        changes = f'<div><h2>Recent changes</h2><ul>{li}</ul></div>'
    body = f"""<title>Model Board</title>
<meta name="claude:viewport-fit-sides" content="cover">
<meta name="description" content="Which of Google, OpenAI and Anthropic has the best model for each task type. Checked every 12 hours.">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600&display=swap">
<style>{CSS}</style>
<header class="top"><div class="wrap">
<p class="eyebrow">Model Board</p>
<h1>Which model is best for what</h1>
<p class="lede">Google, OpenAI and Anthropic compared on {s["tasks"]} task types. Checked every 12 hours. Republished only when a result changes.</p>
<p class="facts"><span>Last change <b>{e(data["updated_at"][:10])}</b></span><span>Source boards published <b>{e(pub)}</b></span><span>Source <b><a href="{e(data["source"]["url"])}">Arena leaderboard dataset</a></b></span></p>
<div class="tally">{tally}</div>
</div></header>
<div class="controls"><div class="wrap">
<input id="q" type="search" placeholder="Find a task or a model: math, design, pitch…" aria-label="Find a task or a model">
<div class="chips" role="group" aria-label="Show tasks led by">
<button type="button" data-lab="all" aria-pressed="true">All</button>
<button type="button" data-lab="google" aria-pressed="false">Google</button>
<button type="button" data-lab="openai" aria-pressed="false">OpenAI</button>
<button type="button" data-lab="anthropic" aria-pressed="false">Anthropic</button>
<button type="button" data-lab="tie" aria-pressed="false">Too close to call</button>
</div><span id="count"></span>
</div></div>
<main><div class="wrap">
{"".join(groups)}
<p class="empty" id="none" hidden>No task matches. Clear the search box or pick All.</p>
</div></main>
<footer class="about"><div class="wrap"><div class="cols">
<div><h2>How the winner is picked</h2><ul>
<li>Each lab's highest-scoring model on the Arena board for that task.</li>
<li>The highest of the three wins.</li>
<li>If another lab's range reaches the winner's range, the row says too close to call. The dashed line on each row marks that cut-off.</li>
<li>A board older than 45 days is marked old data.</li>
</ul></div>
<div><h2>Limits</h2><ul>
<li>Arena scores are votes on which answer people preferred. They are not accuracy tests.</li>
<li>Only three labs are compared. Each row says where the winner sits among all labs.</li>
<li>Names such as (High) are the thinking setting Arena tested.</li>
<li>Data: Arena Leaderboard Dataset, {e(data["source"]["license"])}.</li>
</ul></div>
<div><h2>For LLMs and scripts</h2><ul>
<li>{link("best.json")} every task, score, range and source.</li>
<li>{link("best.md")} the same as Markdown tables.</li>
<li>{link("llms.txt")} a short guide to both.</li>
</ul></div>
{changes}
</div></div></footer>
<script>{JS}</script>
"""
    if not full:
        return body
    head, rest = body.split("<header", 1)
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + head.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', "")
            + "</head><body>\n<header" + rest + "</body></html>\n")
