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


# ---------------------------------------------------------------- the page

CSS = """
/* Layout: an opening where the visitor picks a job and gets an answer in place; a short board note;
   then a dense list of tasks with one evidence panel beside it.
   Weight: the task is the anchor everywhere. A model is emphasised only when the board supports a lead. */
:root {
  --bg: #f5f1e8; --surface: #fffdf8; --sunk: #ede7da; --ink: #1c1a16; --muted: #686256; --line: #d9d1c1; --accent: #2b3cb8;
  --google: #1f5fc4; --openai: #0b7f69; --anthropic: #b84a22;
  --ok: #17703f; --warn: #8a5a00; --off: #6f695d;
  --lift: 0 1px 2px rgba(40,32,16,.07), 0 18px 36px -20px rgba(40,32,16,.35);
  --display: "Bricolage Grotesque", "Avenir Next", "Segoe UI", sans-serif;
  --body: "IBM Plex Sans", "Segoe UI", Helvetica, Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #15130f; --surface: #1e1b16; --sunk: #100f0c; --ink: #efe9dc; --muted: #a8a192; --line: #37322a; --accent: #9aa6ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #958e80;
  --lift: 0 1px 2px rgba(0,0,0,.5), 0 18px 36px -20px rgba(0,0,0,.9); color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #15130f; --surface: #1e1b16; --sunk: #100f0c; --ink: #efe9dc; --muted: #a8a192; --line: #37322a; --accent: #9aa6ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #958e80;
  --lift: 0 1px 2px rgba(0,0,0,.5), 0 18px 36px -20px rgba(0,0,0,.9); color-scheme: dark }
* { box-sizing: border-box }
[hidden] { display: none !important }
html { scroll-behavior: smooth }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--body); font-size: 16px; line-height: 1.55 }
.wrap { max-width: 1280px; margin: 0 auto; padding-left: max(18px, env(safe-area-inset-left, 0px)); padding-right: max(18px, env(safe-area-inset-right, 0px)) }
a { color: var(--accent) }
button { font: inherit; color: inherit }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; border-radius: 4px }
.google { --c: var(--google) } .openai { --c: var(--openai) } .anthropic { --c: var(--anthropic) }
.mono, .label { font-family: var(--mono); font-size: .76rem; letter-spacing: .09em; text-transform: uppercase; color: var(--muted) }
h2 { font-family: var(--display); font-size: clamp(1.4rem, 2.6vw, 1.8rem); line-height: 1.12; margin: 0; letter-spacing: -.015em; text-wrap: balance }
#bar { position: fixed; inset: 0 auto auto 0; height: 3px; width: 0; background: var(--ink); z-index: 30 }

/* masthead */
.mast { border-bottom: 2px solid var(--ink) }
.mast .wrap { display: flex; align-items: baseline; justify-content: space-between; gap: 1rem; flex-wrap: wrap; padding-block: .8rem .6rem }
.brand { font-family: var(--display); font-weight: 700; font-size: 1.35rem; letter-spacing: -.02em; color: var(--ink); text-decoration: none }
.brand small { font-family: var(--mono); font-weight: 400; font-size: .72rem; letter-spacing: .09em; text-transform: uppercase; color: var(--muted); margin-left: .6rem }
.mast nav { display: flex; gap: 1.1rem; font-size: .9rem } .mast nav a { color: var(--muted); text-decoration: none } .mast nav a:hover { color: var(--ink) }

/* opening: pick a job, get an answer in the same place */
.hero { padding-block: 2.5rem 2rem; border-bottom: 1px solid var(--line) }
.hero .wrap { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.05fr); gap: 2rem 3.5rem; align-items: start }
h1 { font-family: var(--display); font-weight: 700; font-size: clamp(2.4rem, 5.6vw, 4.2rem); line-height: 1; margin: .5rem 0 .9rem; letter-spacing: -.03em; text-wrap: balance }
.lede { max-width: 44ch; margin: 0 0 1.3rem; color: var(--muted); font-size: 1.08rem }
.ask { display: flex; align-items: center; gap: .6rem; border: 2px solid var(--ink); border-radius: 14px; background: var(--surface); padding: .2rem .9rem; max-width: 34rem }
.ask span { font-family: var(--mono); color: var(--muted) }
.ask input, #q2 { font: inherit; color: var(--ink); background: transparent; border: 0; outline: 0; flex: 1 1 auto; min-width: 0; padding: .65rem 0 }
.ask:focus-within { outline: 3px solid var(--accent); outline-offset: 2px }
.intents { display: flex; flex-wrap: wrap; gap: .45rem; margin: 1rem 0 0; max-width: 36rem }
.intent, .chips button { cursor: pointer; border: 1px solid var(--line); background: var(--surface); border-radius: 999px; padding: .42rem .85rem; font-size: .92rem; transition: background .14s, border-color .14s, color .14s }
.intent:hover, .chips button:hover { border-color: var(--ink) }
.intent[aria-pressed="true"], .chips button[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink) }
.tally { margin: 1.6rem 0 0; max-width: 34rem }
.split { display: flex; height: 8px; border-radius: 4px; overflow: hidden; gap: 2px; margin: .45rem 0 .5rem }
.split span { background: var(--ok) }
.split .tie { background: repeating-linear-gradient(135deg, var(--warn) 0 4px, color-mix(in srgb, var(--warn) 30%, transparent) 4px 8px) }
.split .one { background: color-mix(in srgb, var(--off) 45%, transparent) }
.tally p { margin: 0; font-size: .92rem; color: var(--muted) } .tally b { color: var(--ink) }

.result { background: var(--surface); border: 1px solid var(--line); border-radius: 20px; box-shadow: var(--lift); padding: 1.1rem 1.3rem 1.3rem; min-width: 0 }
.tabcap { margin: 0 0 .5rem }
.tabs { display: flex; gap: .3rem; overflow-x: auto; scrollbar-width: none; margin: 0 -.3rem .9rem; padding: 0 .3rem .1rem; border-bottom: 1px solid var(--line) }
.tabs::-webkit-scrollbar { display: none }
.tabs button { flex: none; cursor: pointer; background: none; border: 0; border-bottom: 3px solid transparent; padding: .4rem .55rem .5rem; font-size: .92rem; color: var(--muted); transition: color .14s, border-color .14s }
.tabs button[aria-selected="true"] { color: var(--ink); font-weight: 600; border-bottom-color: var(--ink) }
.p-title { font-size: clamp(1.5rem, 3vw, 2.1rem); margin-bottom: .5rem }
.more { display: inline-block; margin-top: .9rem; font-weight: 600; text-decoration: none } .more:hover { text-decoration: underline }
.p-none { color: var(--muted); margin: 1rem 0 }
.swap > * { animation: settle .24s ease both }
@keyframes settle { from { opacity: 0; transform: translateY(6px) } to { opacity: 1; transform: none } }

/* the three result states */
.row summary > .state { justify-self: end }
.state { display: inline-flex; align-items: center; gap: .35rem; font-size: .78rem; font-weight: 600; padding: .14rem .6rem; border-radius: 999px; white-space: nowrap }
.state.clear { color: var(--surface); background: var(--ok) }
.state.tie { color: var(--warn); border: 1.5px solid var(--warn); background: repeating-linear-gradient(135deg, transparent 0 5px, color-mix(in srgb, var(--warn) 14%, transparent) 5px 10px) }
.state.only, .state.off { color: var(--off); border: 1.5px dashed var(--off) }
.state.old { color: var(--warn); border: 1.5px dashed var(--warn); margin-left: .35rem }
.lab { display: inline-flex; align-items: center; gap: .35rem; font-size: .84rem; font-weight: 600; color: var(--c) }
.lab i { width: .6rem; height: .6rem; border-radius: 50%; background: var(--c) }
.answer { display: grid; gap: .65rem }
.a-pick strong { display: block; font-family: var(--display); font-weight: 700; font-size: 1.55rem; line-height: 1.12; letter-spacing: -.01em; overflow-wrap: anywhere }
.a-con { list-style: none; margin: 0; padding: 0; display: flex; flex-wrap: wrap; gap: .5rem }
.a-con li { flex: 1 1 11rem; min-width: 0; border: 1px solid var(--line); border-radius: 12px; padding: .5rem .7rem; background: var(--bg) }
.a-con strong { display: block; font-family: var(--display); font-weight: 700; font-size: 1.1rem; line-height: 1.2; overflow-wrap: anywhere }
.a-con .or { flex: 0 0 auto; border: 0; background: none; padding: 0; align-self: center; color: var(--muted); font-family: var(--mono); font-size: .8rem }
.answer.s-only .a-pick strong { color: var(--muted); font-size: 1.25rem }
.a-why { margin: 0; color: var(--muted); font-size: .95rem; max-width: 60ch }
.chart { display: grid; gap: .5rem; margin-top: .2rem }
.chart .r { display: grid; grid-template-columns: 5.4rem minmax(0, 1fr) 3.4rem; gap: .6rem; align-items: center; font-size: .84rem; --lc: var(--c) }
.chart .s { font-family: var(--mono); font-variant-numeric: tabular-nums; text-align: right }
.chart .none { grid-column: 2 / -1; color: var(--muted); font-style: italic }
.track { position: relative; height: 12px; border-radius: 6px; background: var(--sunk) }
.track::after { content: ""; position: absolute; top: -4px; bottom: -4px; left: var(--cut); border-left: 1.5px dashed var(--muted) }
.band { position: absolute; top: -4px; bottom: -4px; left: var(--b0); width: var(--bw); transform-origin: left center; animation: band .24s ease .12s both }
.s-tie .band { background: color-mix(in srgb, var(--warn) 30%, transparent) } .s-clear .band { background: color-mix(in srgb, var(--ok) 24%, transparent) }
@keyframes band { from { transform: scaleX(0) } to { transform: none } }
.rng { position: absolute; top: 4px; height: 4px; border-radius: 2px; background: var(--lc); opacity: .55 }
.pt { position: absolute; top: 1px; width: 10px; height: 10px; margin-left: -5px; border-radius: 50%; background: var(--lc); box-shadow: 0 0 0 2px var(--surface) }
.legend { margin: 0; font-size: .8rem; color: var(--muted) }
.legend i { display: inline-block; width: 1.4rem; height: .6rem; vertical-align: baseline; margin-right: .3rem; border-radius: 2px }
.s-tie .legend i { background: color-mix(in srgb, var(--warn) 30%, transparent) } .s-clear .legend i { background: color-mix(in srgb, var(--ok) 24%, transparent) }

/* board note */
.note { padding-block: 2rem; border-bottom: 1px solid var(--line) }
.note .wrap { display: grid; grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr); gap: 1.5rem 3.5rem }
.note ul { margin: .8rem 0 0; padding: 0; list-style: none; display: grid; gap: .7rem }
.note li { padding-left: 1rem; border-left: 3px solid var(--ink); max-width: 62ch }
.note li a { font-weight: 600; white-space: nowrap }
.fresh { margin: .8rem 0 0; display: grid; gap: .1rem }
.fresh div { display: grid; grid-template-columns: 9.5rem minmax(0, 1fr); gap: .8rem; padding: .5rem 0; border-top: 1px solid var(--line); font-size: .93rem }
.fresh dt { color: var(--muted) } .fresh dd { margin: 0; font-family: var(--mono); font-size: .86rem }
#fresh-note { margin: .6rem 0 0; padding: .55rem .8rem; border: 1.5px solid var(--accent); border-radius: 10px; font-size: .9rem; display: flex; gap: .8rem; align-items: center; justify-content: space-between }
#fresh-note button { cursor: pointer; border: 0; background: var(--accent); color: var(--surface); border-radius: 999px; padding: .3rem .8rem; font-weight: 600 }
.leads { grid-column: 1 / -1; min-width: 0 }
.rail { display: flex; gap: .7rem; overflow-x: auto; scroll-snap-type: x proximity; padding: .7rem 2px .8rem; scrollbar-width: thin; overscroll-behavior-x: contain }
.rcard { flex: 0 0 min(72vw, 225px); scroll-snap-align: start; text-decoration: none; color: var(--ink); border: 1px solid var(--line); border-radius: 14px; background: var(--surface); padding: .8rem .9rem; display: flex; flex-direction: column; gap: .3rem; transition: border-color .14s }
.rcard:hover { border-color: var(--ink) }
.rcard .t { font-family: var(--display); font-weight: 700; font-size: 1.15rem; line-height: 1.15 }
.rcard .m { font-size: .86rem; overflow-wrap: anywhere } .rcard .g { margin-top: auto; font-size: .8rem; color: var(--muted) }

/* sticky filters */
.controls { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 10; padding-block: .6rem; border-bottom: 1px solid var(--line); background: color-mix(in srgb, var(--bg) 90%, transparent); -webkit-backdrop-filter: blur(10px); backdrop-filter: blur(10px) }
.controls .wrap { display: flex; gap: .6rem; align-items: center }
#q2 { flex: 0 1 15rem; min-width: 8rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); padding: .42rem .85rem }
.chips { display: flex; gap: .35rem; overflow-x: auto; scrollbar-width: none; flex: 1 1 auto; min-width: 0; padding: 2px }
.chips::-webkit-scrollbar { display: none }
.chips button { flex: none; font-size: .88rem; padding: .36rem .75rem; display: inline-flex; align-items: center; gap: .4rem }
.chips button i { width: .55rem; height: .55rem; border-radius: 50%; background: var(--c) }
#count { flex: none; font-family: var(--mono); font-size: .8rem; color: var(--muted) }
#reset { flex: none; cursor: pointer; border: 0; background: none; color: var(--accent); font-weight: 600; font-size: .88rem; padding: .3rem }

/* board: sections, dense list, evidence panel */
.board { display: grid; grid-template-columns: 12.5rem minmax(0, 1fr); gap: 2.2rem; padding-block: 1.5rem 3rem; align-items: start }
.toc { position: sticky; top: 4.6rem; display: grid; gap: .1rem; font-size: .92rem }
.toc p { margin: 0 0 .4rem }
.toc a { display: flex; justify-content: space-between; gap: .5rem; padding: .38rem .6rem; border-left: 3px solid transparent; color: var(--muted); text-decoration: none; transition: color .14s, border-color .14s }
.toc a span { font-family: var(--mono); font-size: .78rem }
.toc a:hover { color: var(--ink) } .toc a.on { color: var(--ink); font-weight: 600; border-left-color: var(--ink) }
.toc a.zero { opacity: .4; pointer-events: none }
section.group { scroll-margin-top: 4.6rem; padding-top: 1.6rem } section.group:first-of-type { padding-top: 0 }
.ghead { display: flex; align-items: baseline; gap: .7rem; flex-wrap: wrap; margin-bottom: .6rem }
.gmeta { margin-left: auto; font-size: .85rem; color: var(--muted) }
.sheet { border: 1px solid var(--line); border-radius: 14px; background: var(--surface); overflow: hidden }
.row { border-top: 1px solid var(--line); scroll-margin-top: 5rem } .row:first-child { border-top: 0 }
.row summary { list-style: none; cursor: pointer; display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: .15rem 1rem; align-items: baseline; padding: .8rem 1rem .85rem; border-left: 4px solid transparent; transition: background .14s, border-color .14s }
.row summary::-webkit-details-marker { display: none }
.row summary:hover { background: color-mix(in srgb, var(--sunk) 55%, transparent) }
.row.sel summary, .row[open] summary { background: var(--sunk); border-left-color: var(--ink) }
.row:target summary { border-left-color: var(--accent) }
.rt { font-family: var(--display); font-weight: 700; font-size: 1.22rem; line-height: 1.2; letter-spacing: -.01em }
.ans { grid-column: 1; font-size: .92rem; color: var(--muted); overflow-wrap: anywhere }
.ans b { color: var(--ink); font-weight: 600 } .ans .lab { font-size: .92rem }
.cta { grid-column: 2; grid-row: 2; font-size: .84rem; font-weight: 600; color: var(--accent); white-space: nowrap }
.ev { padding: .4rem 1rem 1.2rem 1.25rem; border-top: 1px dashed var(--line); display: grid; gap: .9rem }
.ev h3 { font-family: var(--display); font-size: 1.5rem; line-height: 1.15; margin: 0; letter-spacing: -.01em }
.row .ev h3 { display: none }
.ev .what { margin: -.6rem 0 0; color: var(--muted); font-size: .92rem }
.tbl { width: 100%; border-collapse: collapse; font-size: .84rem }
.tbl th { text-align: left; font-weight: 400; padding: .3rem .5rem .3rem 0; border-bottom: 1px solid var(--line) }
.tbl td { padding: .4rem .5rem .4rem 0; border-bottom: 1px solid var(--line); vertical-align: top; overflow-wrap: anywhere }
.tbl td.n { font-family: var(--mono); font-variant-numeric: tabular-nums; white-space: nowrap }
.facts { margin: 0; display: grid; gap: .1rem; font-size: .86rem }
.facts div { display: grid; grid-template-columns: 8.2rem minmax(0, 1fr); gap: .6rem; padding: .3rem 0 }
.facts dt { color: var(--muted) } .facts dd { margin: 0; overflow-wrap: anywhere }
.insp { display: none }
.empty { padding: 2rem 0; color: var(--muted) } .empty button { cursor: pointer; border: 0; background: none; color: var(--accent); font-weight: 600; padding: 0 }
.fl .row:not([hidden]) { animation: settle .2s ease both }

.changes { margin-top: 2.5rem; padding-top: 1.5rem; border-top: 2px solid var(--ink); scroll-margin-top: 5rem }
.changes ul { margin: .6rem 0 0; padding-left: 1.1rem } .changes li { margin-bottom: .3rem } .changes p { color: var(--muted); max-width: 62ch }
.about { border-top: 1px solid var(--line); padding-block: 2.25rem 4rem; scroll-margin-top: 4rem }
.about h2 { font-size: 1.15rem }
.about .cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem 2.5rem }
.about ul { margin: .4rem 0 0; padding-left: 1.1rem } .about li { margin-bottom: .35rem; max-width: 58ch; color: var(--muted) }
code { font-family: var(--mono); font-size: .9em }
#top { position: fixed; right: max(18px, env(safe-area-inset-right, 0px)); bottom: 18px; z-index: 15; width: 2.6rem; height: 2.6rem; border-radius: 50%; border: 1px solid var(--line); background: var(--surface); cursor: pointer; opacity: 0; pointer-events: none; transition: opacity .2s }
#top.show { opacity: 1; pointer-events: auto }

@media (min-width: 1100px) {
  .js .board { grid-template-columns: 12.5rem minmax(0, 1fr) minmax(0, 27rem) }
  .js .insp { display: grid; gap: .9rem; align-content: start; position: sticky; top: 4.6rem; max-height: calc(100vh - 5.6rem); overflow: auto; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; box-shadow: var(--lift); padding: 1.2rem 1.3rem 1.4rem }
  .js .row .cta::after { content: " →" }
}
@media (max-width: 980px) {
  .hero .wrap, .note .wrap { grid-template-columns: minmax(0, 1fr) } .hero { padding-block: 1.75rem }
  .board { grid-template-columns: minmax(0, 1fr); gap: 0; padding-top: 1rem }
  .toc { position: static; display: flex; overflow-x: auto; gap: .4rem; scrollbar-width: none; padding-bottom: .8rem }
  .toc p { display: none } .toc a { flex: none; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); padding: .32rem .75rem }
  .toc a.on { border-color: var(--ink) }
}
@media (max-width: 620px) {
  .controls .wrap { flex-wrap: wrap } #q2 { flex: 1 1 10rem } .chips { flex: 1 1 100%; order: 3 }
  .mast nav { display: none } .gmeta { margin-left: 0; flex-basis: 100% }
  .row summary { grid-template-columns: minmax(0, 1fr) } .cta { grid-column: 1; grid-row: auto } .row summary > .state { justify-self: start; grid-row: 2 }
  .chart .r { grid-template-columns: 4.8rem minmax(0, 1fr) 3.2rem } .fresh div { grid-template-columns: 7.5rem minmax(0, 1fr) }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto }
  .swap > *, .band, .fl .row:not([hidden]) { animation: none }
  .intent, .chips button, .tabs button, .row summary, .toc a, .rcard { transition: none }
}
"""

JS = """
(function () {
  var d = document, id = function (x) { return d.getElementById(x); };
  var $ = function (s, r) { return [].slice.call((r || d).querySelectorAll(s)); };
  d.documentElement.classList.add('js');
  var reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, wide = matchMedia('(min-width: 1100px)');
  var rows = $('.row'), byId = {}, selected = null, insp = id('insp'), board = id('board');
  rows.forEach(function (r) { byId[r.id] = r; });
  function replay(el, cls) { el.classList.remove(cls); void el.offsetWidth; el.classList.add(cls); }

  /* one selected task. Wide screens: its evidence fills the side panel. Narrow: it opens in place. */
  function select(r, scroll) {
    if (!r) return;
    selected = r;
    rows.forEach(function (x) { x.classList.toggle('sel', x === r); if (wide.matches || x !== r) x.open = false; });
    if (wide.matches) { insp.innerHTML = r.querySelector('.ev').innerHTML; replay(insp, 'swap'); } else { r.open = true; }
    if (scroll) r.scrollIntoView({ block: 'center', behavior: reduce ? 'auto' : 'smooth' });
  }
  rows.forEach(function (r) { r.querySelector('summary').addEventListener('click', function (ev) {
    if (wide.matches) { ev.preventDefault(); select(r, false); return; }
    selected = r; rows.forEach(function (x) { x.classList.toggle('sel', x === r); if (x !== r) x.open = false; });
  }); });
  wide.addEventListener('change', function () { select(selected || rows[0], false); });

  /* the opening: a job or a search fills the tabs, a tab fills the answer */
  var panel = id('panel'), tabs = id('tabs'), cap = id('tabcap'), intents = $('.intent');
  function show(taskId) {
    var r = byId[taskId]; if (!r) return;
    $('button', tabs).forEach(function (b) { b.setAttribute('aria-selected', String(b.dataset.task === taskId)); });
    var h = d.createElement('h2'); h.className = 'p-title'; h.textContent = r.dataset.label;
    var a = d.createElement('a'); a.className = 'more'; a.href = '#' + taskId; a.textContent = 'Why this result? \\u2192';
    panel.innerHTML = ''; panel.appendChild(h); panel.appendChild(r.querySelector('.answer').cloneNode(true)); panel.appendChild(a);
    replay(panel, 'swap');
  }
  function setTabs(ids, caption, emptyText) {
    tabs.innerHTML = ''; cap.textContent = caption;
    ids.forEach(function (t) {
      var b = d.createElement('button'); b.type = 'button'; b.setAttribute('role', 'tab'); b.dataset.task = t; b.textContent = byId[t].dataset.label;
      b.addEventListener('click', function () { show(t); }); tabs.appendChild(b);
    });
    tabs.hidden = !ids.length;
    if (ids.length) show(ids[0]); else { panel.innerHTML = ''; var p = d.createElement('p'); p.className = 'p-none'; p.textContent = emptyText; panel.appendChild(p); }
  }
  function pickIntent(b) {
    intents.forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
    setTabs(b.dataset.tasks.split(' ').filter(function (t) { return byId[t]; }), b.textContent, '');
  }
  intents.forEach(function (b) { b.addEventListener('click', function () { if (q.value) { q.value = q2.value = ''; paint(); } pickIntent(b); }); });

  /* search and filters: rows, section counts, side list, summary and empty state all change together */
  var q = id('q'), q2 = id('q2'), state = 'all', chips = $('.chips button'), count = id('count'), reset = id('reset');
  function paint(fromSearch) {
    var text = q.value.trim().toLowerCase(), shown = [];
    rows.forEach(function (r) {
      var ok = (state === 'all' || r.dataset.state === state || (r.dataset.state === 'clear' && r.dataset.lab === state)) && (!text || r.dataset.text.indexOf(text) !== -1);
      r.hidden = !ok; if (ok) shown.push(r);
    });
    var filtered = state !== 'all' || !!text;
    $('section.group').forEach(function (s) {
      var all = $('.row', s), n = all.filter(function (x) { return !x.hidden; }).length, m = s.querySelector('.gmeta');
      s.hidden = !n; m.textContent = filtered ? n + ' shown of ' + all.length : m.dataset.full;
      var a = d.querySelector('.toc a[href="#' + s.id + '"]');
      if (a) { a.querySelector('span').textContent = filtered ? n + '/' + all.length : all.length; a.classList.toggle('zero', !n);
        if (n) a.removeAttribute('aria-disabled'); else a.setAttribute('aria-disabled', 'true'); }
    });
    id('none').hidden = shown.length !== 0;
    count.textContent = filtered ? shown.length + ' of ' + rows.length + ' shown' : rows.length + ' tasks';
    reset.hidden = !filtered;
    if (fromSearch) {
      if (text) { intents.forEach(function (x) { x.setAttribute('aria-pressed', 'false'); });
        setTabs(shown.slice(0, 5).map(function (r) { return r.id; }), shown.length + (shown.length === 1 ? ' match' : ' matches') + ' for \\u201c' + text + '\\u201d', 'No task matches. Try another word, or pick a job above.'); }
      else pickIntent(intents[0]);
    }
    if (wide.matches && shown.length && (!selected || selected.hidden)) select(shown[0], false);
    replay(board, 'fl');
  }
  [q, q2].forEach(function (el) { el.addEventListener('input', function () { (el === q ? q2 : q).value = el.value; paint(true); }); });
  chips.forEach(function (b) { b.addEventListener('click', function () {
    state = b.dataset.state; chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c === b)); }); paint(false); }); });
  function clearAll() { q.value = q2.value = ''; state = 'all'; chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c.dataset.state === 'all')); }); paint(true); }
  reset.addEventListener('click', clearAll); id('none-reset').addEventListener('click', clearAll);

  function fromHash() {
    var r = byId[location.hash.slice(1)]; if (!r) return false;
    if (r.hidden) clearAll();
    select(r, true); return true;
  }
  addEventListener('hashchange', fromHash);
  paint(false);
  if (!fromHash() && wide.matches) select(rows[0], false);

  /* reading bar, side list highlight, back to top */
  var bar = id('bar'), top = id('top'), links = $('.toc a'), ticking = false;
  var marks = links.map(function (a) { return id(a.getAttribute('href').slice(1)); });
  function onScroll() {
    ticking = false;
    var max = d.documentElement.scrollHeight - innerHeight;
    bar.style.width = (max > 0 ? 100 * scrollY / max : 0) + '%';
    top.classList.toggle('show', scrollY > 900);
    var cur = -1;
    marks.forEach(function (m, i) { if (m && !m.hidden && m.getBoundingClientRect().top < 160) cur = i; });
    links.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
  }
  addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  top.addEventListener('click', function () { scrollTo({ top: 0, behavior: reduce ? 'auto' : 'smooth' }); });

  /* checked at 05:17 and 17:17 UTC. status.json says when the last check really ran and whether this page is behind it. */
  var nx = id('next');
  function tick() {
    var n = new Date(), best = null;
    [0, 1].forEach(function (day) { [5, 17].forEach(function (h) {
      var t = Date.UTC(n.getUTCFullYear(), n.getUTCMonth(), n.getUTCDate() + day, h, 17);
      if (t > n && (best === null || t < best)) best = t; }); });
    var m = Math.round((best - n) / 60000), h = Math.floor(m / 60);
    nx.textContent = 'next in about ' + (h ? h + ' h ' : '') + (m % 60) + ' min';
  }
  tick(); setInterval(tick, 60000);
  if (window.fetch && location.protocol !== 'file:') {
    fetch('status.json', { cache: 'no-store' }).then(function (r) { return r.ok ? r.json() : null; }).then(function (s) {
      if (!s || !s.checked_at) return;
      var t = new Date(s.checked_at);
      id('checked').textContent = t.toISOString().slice(0, 16).replace('T', ' ') + ' UTC';
      if (s.fingerprint && s.fingerprint !== d.body.dataset.fp) id('fresh-note').hidden = false;
    }).catch(function () {});
  }
  id('fresh-go').addEventListener('click', function () { location.reload(); });
})();
"""

STATE = {"clear": ("clear", "Clear lead"), "tie": ("tie", "Too close to call"), "only_entry": ("only", "One lab only")}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%231c1a16'/%3E"
        "%3Crect x='6' y='8' width='20' height='4' rx='2' fill='%2374a9ff'/%3E%3Crect x='6' y='14' width='14' height='4' rx='2' fill='%234fcfb2'/%3E"
        "%3Crect x='6' y='20' width='9' height='4' rx='2' fill='%23f0906a'/%3E%3C/svg%3E")


def day(iso):
    """2026-11-22 -> 22 Nov 2026"""
    y, m, dd = iso[:10].split("-")
    return f"{int(dd)} {MONTHS[int(m) - 1]} {y}"


def gap_text(t, gap):
    """A gap in words. Ratings are whole points; the agent board is a small decimal with no unit."""
    if abs(t["winner"]["score"]) < 20:
        return f"{gap:.3f}"
    if gap < 1:
        return "less than 1 point"
    return f"{gap:.0f} point" + ("" if round(gap) == 1 else "s")


def joined(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def others(t):
    return sorted((lab for lab in LABS if t["labs"][lab] and lab != t["winner"]["lab"]), key=lambda lab: -t["labs"][lab]["score"])


def explain(data, t):
    """One or two plain sentences on why the board does, or does not, support a leader."""
    w, name = t["winner"], lambda lab: lab_name(data, lab)
    if t["verdict"] == "only_entry":
        missing = [name(lab) for lab in LABS if not t["labs"][lab]]
        return (f"Only {name(w['lab'])} is ranked on this board. {joined(missing)} {'have' if len(missing) > 1 else 'has'} no entry, "
                "so there is nothing to compare it with.")
    if t["verdict"] == "clear":
        near = max(others(t), key=lambda lab: t["labs"][lab]["ci_high"])
        return (f"{name(w['lab'])}'s whole range sits above the others. {name(near)}'s range stops "
                f"{gap_text(t, w['ci_low'] - t['labs'][near]['ci_high'])} short of it.")
    tied = [name(lab) for lab in t["tied_with"]]
    return (f"{joined(tied)}'s range{'s reach' if len(tied) > 1 else ' reaches'} into {name(w['lab'])}'s. The scores are "
            f"{gap_text(t, t['gap_to_next'])} apart, which is less than the uncertainty, so this board cannot separate them.")


def chart_html(data, t):
    """Each lab's range on one shared scale. The shaded band is the overlap (tie) or the gap (clear lead)."""
    w = t["winner"]
    present = [t["labs"][lab] for lab in LABS if t["labs"][lab]]
    lo, hi = min(v["ci_low"] for v in present), max(v["ci_high"] for v in present)
    span = (hi - lo) or 1.0
    x = lambda v: 4 + 92 * (v - lo) / span
    cut, band, legend = x(w["ci_low"]), "", ""
    if t["verdict"] == "tie":
        top = max(t["labs"][lab]["ci_high"] for lab in t["tied_with"])
        band = f'--b0:{cut:.1f}%;--bw:{max(x(min(top, w["ci_high"])) - cut, 1):.1f}%'
        legend = '<p class="legend"><i></i>Shaded: where the ranges overlap. Dashed line: the leader\'s low end.</p>'
    elif t["verdict"] == "clear":
        near = max(t["labs"][lab]["ci_high"] for lab in others(t))
        band = f'--b0:{x(near):.1f}%;--bw:{max(cut - x(near), 1):.1f}%'
        legend = '<p class="legend"><i></i>Shaded: the gap no other range crosses. Dashed line: the leader\'s low end.</p>'
    rows = []
    for lab in [w["lab"]] + others(t) + [lab for lab in LABS if not t["labs"][lab]]:
        v = t["labs"][lab]
        if not v:
            rows.append(f'<div class="r {lab}"><span class="lab"><i></i>{e(lab_name(data, lab))}</span><span class="none">no entry on this board</span></div>')
            continue
        a, b = x(v["ci_low"]), x(v["ci_high"])
        rows.append(f'<div class="r {lab}"><span class="lab"><i></i>{e(lab_name(data, lab))}</span><span class="track">'
                    + ('<span class="band"></span>' if band else "")
                    + f'<span class="rng" style="left:{a:.1f}%;width:{max(b - a, 1.5):.1f}%"></span><span class="pt" style="left:{x(v["score"]):.1f}%"></span></span>'
                    f'<span class="s">{num(v["score"])}</span></div>')
    return f'<div class="chart" style="--cut:{cut:.1f}%;{band}" role="img" aria-label="{e(explain(data, t))}">{"".join(rows)}</div>{legend}'


def answer_html(data, t):
    """The answer in one of three shapes: one emphasised model, balanced contenders, or a neutral single entry."""
    if t["status"] != "ok":
        return f'<div class="answer s-off"><p><span class="state off">Not checked</span></p><p class="a-why">{e(t["reason"] or "")} No answer is shown until the source can be read again.</p></div>'
    w, (cls, label) = t["winner"], STATE[t["verdict"]]
    old = '<span class="state old">Old data</span>' if t["source"]["stale"] else ""
    who = lambda lab: f'<span class="lab {lab}"><i></i>{e(lab_name(data, lab))}</span>'
    if t["verdict"] == "tie":
        items = '<li class="or">or</li>'.join(f'<li>{who(lab)}<strong>{e(t["labs"][lab]["model"])}</strong></li>' for lab in [w["lab"]] + t["tied_with"])
        pick = f'<ul class="a-con">{items}</ul>'
    else:
        pick = f'<div class="a-pick">{who(w["lab"])}<strong>{e(w["model"])}</strong></div>'
    return (f'<div class="answer s-{cls}"><p style="margin:0"><span class="state {cls}">{label}</span>{old}</p>{pick}'
            f'<p class="a-why">{e(explain(data, t))}</p>{chart_html(data, t)}</div>')


def changed_text(data, t):
    hit = next((c for c in data["changes"] if c["task"] == t["id"]), None)
    if hit:
        return f"{day(hit['date'])}: was {hit['from'].get('model')}"
    return f"No change recorded since tracking began on {day(data['tracking_since'])}"


def evidence_html(data, t):
    src = t["source"]
    head = f'<h3>{e(t["label"])}</h3><p class="what">{e(t["what"])}</p>'
    if t["status"] != "ok":
        return head + answer_html(data, t) + f'<dl class="facts"><div><dt>Source</dt><dd>Arena · {e(src["config"])} / {e(src["category"])}</dd></div></dl>'
    trs = []
    for lab in [t["winner"]["lab"]] + others(t):
        v = t["labs"][lab]
        votes = f'{v["votes"]:,}' if v.get("votes") is not None else "n/a"
        trs.append(f'<tr><td><span class="lab {lab}"><i></i>{e(lab_name(data, lab))}</span></td><td>{e(v["model"])}</td>'
                   f'<td class="n">{num(v["score"])}</td><td class="n">{num(v["ci_low"])}–{num(v["ci_high"])}</td><td class="n">{votes}</td></tr>')
    unit = "Votes" if abs(t["winner"]["score"]) >= 20 else "Samples"
    table = (f'<table class="tbl"><thead><tr><th class="mono">Lab</th><th class="mono">Model and setting</th><th class="mono">Score</th>'
             f'<th class="mono">Range</th><th class="mono">{unit}</th></tr></thead><tbody>{"".join(trs)}</tbody></table>')
    facts = (f'<dl class="facts"><div><dt>Source published</dt><dd>{e(day(src["published"]))}</dd></div>'
             f'<div><dt>Result changed</dt><dd>{e(changed_text(data, t))}</dd></div>'
             f'<div><dt>Among all labs</dt><dd>{e(position_text(data, t))}</dd></div>'
             f'<div><dt>Board</dt><dd>Arena · {e(src["config"])} / {e(src["category"])} · {src["models_ranked"]} models ranked</dd></div>'
             f'<div><dt>Limits</dt><dd>These are people\'s votes on which answer they preferred, not accuracy tests. Only three labs are compared.</dd></div></dl>')
    return head + answer_html(data, t) + table + facts


def row_html(data, t):
    """A compact row. The task is the largest thing; a model is named in bold only when the board supports a lead."""
    lab = lambda x: f'<span class="lab {x}"><i></i>{e(lab_name(data, x))}</span>'
    if t["status"] != "ok":
        state, lead_lab, cls, label, ans = "unchecked", "", "off", "Not checked", "The source could not be read on the last check."
        text = t["label"] + " " + t["what"]
    else:
        w, (cls, label) = t["winner"], STATE[t["verdict"]]
        state, lead_lab = {"only_entry": "only"}.get(t["verdict"], t["verdict"]), w["lab"]
        if t["verdict"] == "clear":
            ans = f'{lab(w["lab"])} <b>{e(w["model"])}</b>, ahead of {e(lab_name(data, others(t)[0]))} by {gap_text(t, t["gap_to_next"])}'
        elif t["verdict"] == "tie":
            ans = " or ".join(f'{lab(x)} {e(t["labs"][x]["model"])}' for x in [w["lab"]] + t["tied_with"])
        else:
            ans = f'Only {lab(w["lab"])} is ranked: {e(w["model"])}'
        text = " ".join([t["label"], t["what"], label, t["source"]["category"]] + [lab_name(data, x) + " " + t["labs"][x]["model"] for x in LABS if t["labs"][x]])
    return (f'<details class="row s-{cls}" id="{e(t["id"])}" data-state="{state}" data-lab="{lead_lab}" data-label="{e(t["label"])}" data-text="{e(text.lower())}">'
            f'<summary><span class="rt">{e(t["label"])}</span><span class="state {cls}">{label}</span><span class="ans">{ans}</span>'
            f'<span class="cta">Why this result?</span></summary><div class="ev">{evidence_html(data, t)}</div></details>')


def board_notes(data):
    """Specific observations worked out from the current snapshot. Each one points at the part of the board it describes."""
    ok = [t for t in data["tasks"] if t["status"] == "ok"]
    name = lambda lab: lab_name(data, lab)
    notes, per = [], []
    for g in data["groups"]:
        rows = [t for t in ok if t["group"] == g["id"]]
        if rows:
            per.append((g, rows, [t for t in rows if t["verdict"] == "clear"]))
    best = max(per, key=lambda p: len(p[2]) / len(p[1]), default=None)
    if best and best[2]:
        g, rows, clear = best
        by = {lab: sum(1 for t in clear if t["winner"]["lab"] == lab) for lab in LABS}
        who = ("all " + name(next(lab for lab in LABS if by[lab]))) if sum(1 for v in by.values() if v) == 1 else ", ".join(f"{name(lab)} {by[lab]}" for lab in LABS if by[lab])
        notes.append(f'<b>{e(g["label"])}</b> is where leads are clearest: {len(clear)} of {len(rows)} tasks, {e(who)}. <a href="#group-{e(g["id"])}">See them →</a>')
    none = [p for p in per if not p[2] and not all(t["verdict"] == "only_entry" for t in p[1])]
    if none:
        n_tasks = sum(len(p[1]) for p in none)
        notes.append(f'No clear lead anywhere in <b>{e(joined([p[0]["label"] for p in none]))}</b>: {n_tasks} tasks, none with a clear lead. '
                     f'<a href="#group-{e(none[0][0]["id"])}">See the first →</a>')
    gaps = {lab: [t for t in ok if not t["labs"][lab]] for lab in LABS}
    if any(gaps.values()):
        parts = [f'{name(lab)} has no entry on {len(v)} board{"" if len(v) == 1 else "s"}' for lab, v in gaps.items() if v]
        first = next(v for v in gaps.values() if v)[0]
        notes.append(f'Coverage is uneven: {e(joined(parts))}. A lone entry is not counted as a win. <a href="#{e(first["id"])}">See one →</a>')
    if data["changes"]:
        c = data["changes"][0]
        notes.append(f'Latest change, {e(day(c["date"]))}: <b>{e(c["label"])}</b> moved from {e(str(c["from"].get("model")))} to {e(str(c["to"].get("model")))}. <a href="#changes">Full log →</a>')
    else:
        notes.append(f'No result has changed since tracking began on {e(day(data["tracking_since"]))}. A quiet board is still a checked board. <a href="#changes">Log →</a>')
    return notes


def page(data, full=True, site_url=""):
    s = data["summary"]
    tasks = {t["id"]: t for t in data["tasks"]}
    ok = [t for t in data["tasks"] if t["status"] == "ok"]
    clear = [t for t in ok if t["verdict"] == "clear"]
    n_clear, n_one = len(clear), s.get("only_entry", 0)
    dates = sorted({t["source"]["published"] for t in ok})
    pub = day(dates[0]) if len(dates) == 1 else f"{day(dates[0])} to {day(dates[-1])}"

    split = f'<span style="flex:{n_clear}"></span>' if n_clear else ""
    split += f'<span class="tie" style="flex:{s["ties"]}"></span>' if s["ties"] else ""
    split += f'<span class="one" style="flex:{n_one}"></span>' if n_one else ""
    tally = f'<b>{n_clear}</b> clear leads · <b>{s["ties"]}</b> too close to call · <b>{n_one}</b> with one lab only'
    if s["unchecked"]:
        tally += f' · <b>{s["unchecked"]}</b> not checked'

    intents = data.get("intents") or []
    chips = "".join(f'<button type="button" class="intent" aria-pressed="{"true" if i == 0 else "false"}" data-tasks="{e(" ".join(it["tasks"]))}">{e(it["label"])}</button>'
                    for i, it in enumerate(intents))
    first = [t for t in (intents[0]["tasks"] if intents else [data["tasks"][0]["id"]]) if t in tasks]
    tab_html = "".join(f'<button type="button" role="tab" data-task="{e(t)}" aria-selected="{"true" if i == 0 else "false"}">{e(tasks[t]["label"])}</button>' for i, t in enumerate(first))
    panel = (f'<h2 class="p-title">{e(tasks[first[0]]["label"])}</h2>{answer_html(data, tasks[first[0]])}'
             f'<a class="more" href="#{e(first[0])}">Why this result? →</a>')

    groups, toc = [], []
    for g in data["groups"]:
        rows = [t for t in data["tasks"] if t["group"] == g["id"]]
        if not rows:
            continue
        nc = sum(1 for t in rows if t["status"] == "ok" and t["verdict"] == "clear")
        meta = f'{len(rows)} tasks · ' + (f'{nc} clear lead{"" if nc == 1 else "s"}' if nc else "no clear lead")
        groups.append(f'<section class="group" id="group-{e(g["id"])}"><div class="ghead"><h2>{e(g["label"])}</h2>'
                      f'<span class="gmeta" data-full="{e(meta)}">{meta}</span></div><div class="sheet">{"".join(row_html(data, t) for t in rows)}</div></section>')
        toc.append(f'<a href="#group-{e(g["id"])}">{e(g["label"])}<span>{len(rows)}</span></a>')

    rail = ""
    if clear:
        cards = "".join(f'<a class="rcard" href="#{e(t["id"])}"><span class="t">{e(t["label"])}</span>'
                        f'<span class="m"><span class="lab {t["winner"]["lab"]}"><i></i>{e(lab_name(data, t["winner"]["lab"]))}</span> {e(t["winner"]["model"])}</span>'
                        f'<span class="g">ahead by {gap_text(t, t["gap_to_next"])}</span></a>' for t in clear)
        rail = (f'<div class="leads"><p class="label">Where the board does name a leader · {n_clear} tasks</p>'
                f'<div class="rail" tabindex="0" aria-label="Tasks with a clear leader">{cards}</div></div>')

    link = (lambda f: f'<a href="{f}"><code>/{f}</code></a>') if full else (lambda f: f'<code>/{f}</code>')
    if data["changes"]:
        li = "".join(f'<li>{e(day(c["date"]))}: <b>{e(c["label"])}</b>: {e(str(c["from"].get("model")))} ({e(str(c["from"].get("verdict")))}) → '
                     f'{e(str(c["to"].get("model")))} ({e(str(c["to"].get("verdict")))})</li>' for c in data["changes"][:12])
        changes = f'<ul>{li}</ul>'
    else:
        changes = (f'<p>Nothing yet. Tracking began on {e(day(data["tracking_since"]))}. A change is logged when a task gets a new leader, '
                   'a lead becomes too close to call, or a close result becomes a clear lead.</p>')
    last_change = day(data["changes"][0]["date"]) if data["changes"] else f"none since {day(data['tracking_since'])}"

    desc = (f"Pick a job and see which of Google, OpenAI and Anthropic has the best model for it. {s['ties']} of {s['tasks']} are too close to call, "
            "and the board says so. Checked every 12 hours.")
    og = ""
    if site_url:
        og = (f'<link rel="canonical" href="{e(site_url)}/">\n<meta property="og:type" content="website">\n<meta property="og:url" content="{e(site_url)}/">\n'
              f'<meta property="og:title" content="Model Board: which AI model is best for what">\n<meta property="og:description" content="{e(desc)}">\n'
              f'<meta property="og:image" content="{e(site_url)}/og.png">\n<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
              f'<meta name="twitter:card" content="summary_large_image">\n')
    head = f"""<title>Model Board: which AI model is best for what</title>
<meta name="description" content="{e(desc)}">
{og}<link rel="icon" href="{ICON}">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700&family=IBM+Plex+Mono:wght@400;600&family=IBM+Plex+Sans:wght@400;600&display=swap">
<style>{CSS}</style>
"""
    body = f"""<div id="bar" aria-hidden="true"></div>
<div class="mast"><div class="wrap">
<a class="brand" href="#top-of-page">Model Board<small>Google · OpenAI · Anthropic</small></a>
<nav aria-label="Page"><a href="#board">All {s["tasks"]} tasks</a><a href="#changes">What changed</a><a href="#method">Method</a><a href="#for-llms">For LLMs</a></nav>
</div></div>
<header class="hero" id="top-of-page"><div class="wrap">
<div>
<p class="label">Which AI model is best for what</p>
<h1>What are you working on?</h1>
<p class="lede">Pick a job. You get the best model of the three labs, or a plain statement that it is too close to call.</p>
<label class="ask"><span aria-hidden="true">/</span><input id="q" type="search" placeholder="Type a job or a model: math, design, pitch…" aria-label="Find a task or a model" autocomplete="off"></label>
<div class="intents" role="group" aria-label="Common jobs">{chips}</div>
<div class="tally"><p class="label">The board today · {s["tasks"]} tasks</p>
<div class="split" role="img" aria-label="{n_clear} clear leads, {s["ties"]} too close to call, {n_one} with one lab only">{split}</div>
<p>{tally}</p></div>
</div>
<div class="result" aria-live="polite">
<p class="label tabcap" id="tabcap">{e(intents[0]["label"]) if intents else "Start here"}</p>
<div class="tabs" id="tabs" role="tablist">{tab_html}</div>
<div id="panel">{panel}</div>
</div>
</div></header>
<section class="note" aria-labelledby="note-h"><div class="wrap">
<div><p class="label">Board note · {e(day(data["updated_at"]))}</p><h2 id="note-h">What the board says right now</h2>
<ul>{"".join(f"<li>{n}</li>" for n in board_notes(data))}</ul></div>
<div><p class="label">How fresh this is</p>
<dl class="fresh">
<div><dt>Last checked</dt><dd><span id="checked">every 12 hours</span> · <span id="next">05:17 and 17:17 UTC</span></dd></div>
<div><dt>Source published</dt><dd>{e(pub)}</dd></div>
<div><dt>Result changed</dt><dd>{e(last_change)}</dd></div>
</dl>
<p id="fresh-note" hidden><span>Newer results are ready.</span><button type="button" id="fresh-go">Show them</button></p>
</div>
{rail}
</div></section>
<div class="controls"><div class="wrap">
<input id="q2" type="search" placeholder="Filter tasks…" aria-label="Filter tasks" autocomplete="off">
<div class="chips" role="group" aria-label="Show">
<button type="button" data-state="all" aria-pressed="true">All</button>
<button type="button" data-state="clear" aria-pressed="false">Clear lead</button>
<button type="button" data-state="tie" aria-pressed="false">Too close to call</button>
<button type="button" data-state="only" aria-pressed="false">One lab only</button>
<button type="button" class="google" data-state="google" aria-pressed="false"><i></i>Google leads</button>
<button type="button" class="openai" data-state="openai" aria-pressed="false"><i></i>OpenAI leads</button>
<button type="button" class="anthropic" data-state="anthropic" aria-pressed="false"><i></i>Anthropic leads</button>
</div><span id="count">{s["tasks"]} tasks</span><button type="button" id="reset" hidden>Clear</button>
</div></div>
<div class="wrap board" id="board">
<nav class="toc" aria-label="Sections"><p class="label">Sections</p>{"".join(toc)}</nav>
<main>
{"".join(groups)}
<p class="empty" id="none" hidden>No task matches that. <button type="button" id="none-reset">Clear the search and filters</button></p>
<section class="changes" id="changes"><p class="label">Log</p><h2>What changed</h2>{changes}</section>
</main>
<aside class="insp ev" id="insp" aria-label="Evidence for the selected task" aria-live="polite"></aside>
</div>
<footer class="about" id="method"><div class="wrap"><div class="cols">
<div><h2>How a result is decided</h2><ul>
<li>Each lab's highest-scoring model on the Arena board for that task.</li>
<li>Clear lead: no other lab's range reaches the leader's range.</li>
<li>Too close to call: another lab's range does reach it. Both are shown with equal weight.</li>
<li>One lab only: the other two are not on that board, so it is not counted as a win.</li>
<li>A board older than 45 days is marked old data.</li>
</ul></div>
<div><h2>Limits</h2><ul>
<li>Arena scores are votes on which answer people preferred. They are not accuracy tests.</li>
<li>Only three labs are compared. Each task says where its leader sits among all labs.</li>
<li>Names such as (High) are the thinking setting Arena tested.</li>
<li>Data: Arena Leaderboard Dataset, {e(data["source"]["license"])}.</li>
</ul></div>
<div id="for-llms"><h2>For LLMs and scripts</h2><ul>
<li>{link("best.json")} every task, score, range and source.</li>
<li>{link("best.md")} the same as Markdown tables.</li>
<li>{link("status.json")} when the last check ran.</li>
<li>{link("llms.txt")} a short guide to all three.</li>
</ul></div>
</div></div></footer>
<button type="button" id="top" aria-label="Back to top">↑</button>
<script>{JS}</script>
"""
    if not full:
        return '<meta name="claude:viewport-fit-sides" content="cover">\n' + head + body
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + head + f'</head><body data-fp="{e(data["fingerprint"])}">\n' + body + "</body></html>\n")
