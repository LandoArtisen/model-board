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
/* Layout: hero with the headline count, a swipe rail of clear leads, then one tile per task.
   Tile order of weight: model name first, task name second, everything else small. */
:root {
  --bg: #f1f3f8; --surface: #ffffff; --ink: #141a2b; --muted: #566076; --line: #d8deea; --accent: #2b3cb8;
  --google: #1f5fc4; --openai: #0b7f69; --anthropic: #b84a22;
  --ok: #17703f; --warn: #8a5a00; --off: #6b7280;
  --shadow: 0 1px 2px rgba(20,26,43,.06), 0 10px 24px -14px rgba(20,26,43,.28);
  --shadow-up: 0 2px 4px rgba(20,26,43,.08), 0 22px 40px -18px rgba(20,26,43,.38);
  --display: "Bricolage Grotesque", "Avenir Next", "Segoe UI", sans-serif;
  --body: "IBM Plex Sans", "Segoe UI", Helvetica, Arial, sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) {
  --bg: #0c1018; --surface: #161b27; --ink: #e9ecf3; --muted: #9ba5ba; --line: #283042; --accent: #96a2ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #8b93a5;
  --shadow: 0 1px 2px rgba(0,0,0,.4), 0 10px 24px -14px rgba(0,0,0,.7);
  --shadow-up: 0 2px 4px rgba(0,0,0,.5), 0 22px 40px -18px rgba(0,0,0,.85); color-scheme: dark } }
:root[data-theme="dark"] {
  --bg: #0c1018; --surface: #161b27; --ink: #e9ecf3; --muted: #9ba5ba; --line: #283042; --accent: #96a2ff;
  --google: #74a9ff; --openai: #4fcfb2; --anthropic: #f0906a; --ok: #62d394; --warn: #e6b450; --off: #8b93a5;
  --shadow: 0 1px 2px rgba(0,0,0,.4), 0 10px 24px -14px rgba(0,0,0,.7);
  --shadow-up: 0 2px 4px rgba(0,0,0,.5), 0 22px 40px -18px rgba(0,0,0,.85); color-scheme: dark }
* { box-sizing: border-box }
[hidden] { display: none !important }
html { scroll-behavior: smooth }
body { margin: 0; background: var(--bg); color: var(--ink); font-family: var(--body); font-size: 16px; line-height: 1.55 }
.wrap { max-width: 1240px; margin: 0 auto; padding-left: max(18px, env(safe-area-inset-left, 0px)); padding-right: max(18px, env(safe-area-inset-right, 0px)) }
a { color: var(--accent) }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 2px; border-radius: 4px }
.google { --c: var(--google) } .openai { --c: var(--openai) } .anthropic { --c: var(--anthropic) } .unchecked { --c: var(--off) }
#bar { position: fixed; inset: 0 auto auto 0; height: 3px; width: 0; background: linear-gradient(90deg, var(--google), var(--openai), var(--anthropic)); z-index: 20 }

/* hero */
.hero { position: relative; overflow: hidden; padding-block: 3rem 2.25rem; border-bottom: 1px solid var(--line);
  background:
    radial-gradient(46rem 26rem at 92% -20%, color-mix(in srgb, var(--google) 20%, transparent), transparent 62%),
    radial-gradient(34rem 22rem at 55% 120%, color-mix(in srgb, var(--openai) 14%, transparent), transparent 62%),
    radial-gradient(38rem 24rem at -8% 0%, color-mix(in srgb, var(--anthropic) 16%, transparent), transparent 62%), var(--bg) }
.hero .wrap { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 2rem 3rem; align-items: center }
.eyebrow { display: inline-flex; align-items: center; gap: .55rem; font-family: var(--mono); font-size: .8rem; letter-spacing: .1em; text-transform: uppercase; color: var(--muted); margin: 0 0 .9rem }
.pulse { width: .55rem; height: .55rem; border-radius: 50%; background: var(--ok); box-shadow: 0 0 0 0 color-mix(in srgb, var(--ok) 60%, transparent); animation: pulse 2.4s infinite }
@keyframes pulse { 70% { box-shadow: 0 0 0 .55rem transparent } 100% { box-shadow: 0 0 0 0 transparent } }
h1 { font-family: var(--display); font-size: clamp(2.3rem, 5.4vw, 3.9rem); line-height: 1.02; margin: 0 0 1rem; text-wrap: balance; letter-spacing: -.02em }
.lede { max-width: 46ch; margin: 0 0 1.4rem; color: var(--muted); font-size: 1.1rem }
.facts { display: flex; flex-wrap: wrap; gap: .5rem; margin: 0; padding: 0; list-style: none; font-size: .88rem }
.facts li { background: color-mix(in srgb, var(--surface) 70%, transparent); border: 1px solid var(--line); border-radius: 999px; padding: .3rem .8rem; color: var(--muted) }
.facts b { color: var(--ink); font-weight: 600 }
.stat { background: var(--surface); border: 1px solid var(--line); border-radius: 22px; padding: 1.5rem 1.6rem 1.4rem; box-shadow: var(--shadow-up) }
.stat .big { font-family: var(--display); font-weight: 700; font-size: clamp(3.2rem, 8vw, 5rem); line-height: .95; letter-spacing: -.03em; font-variant-numeric: tabular-nums; display: block }
.stat .big small { font-size: .42em; font-weight: 500; color: var(--muted); letter-spacing: 0 }
.stat .cap { margin: .35rem 0 1.1rem; font-size: 1.1rem; font-weight: 600 }
.split { display: flex; height: 16px; border-radius: 8px; overflow: hidden; gap: 2px; margin-bottom: 1rem }
.split span { background: var(--c); min-width: 6px }
.split .tie { background: repeating-linear-gradient(135deg, var(--off) 0 5px, color-mix(in srgb, var(--off) 35%, transparent) 5px 10px) }
.split .one { background: color-mix(in srgb, var(--off) 45%, transparent) }
.key { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fit, minmax(9.5rem, 1fr)); gap: .45rem 1rem; font-size: .9rem }
.key li { display: flex; align-items: baseline; gap: .45rem; color: var(--muted) }
.key i { flex: none; width: .7rem; height: .7rem; border-radius: 3px; background: var(--c); transform: translateY(.05rem) }
.key .tie i { background: repeating-linear-gradient(135deg, var(--off) 0 3px, transparent 3px 6px); outline: 1px solid var(--off) }
.key .one i { background: color-mix(in srgb, var(--off) 45%, transparent) }
.key b { color: var(--ink); font-family: var(--display); font-size: 1.15rem; font-variant-numeric: tabular-nums }

/* rail of clear leads */
.spot { padding-block: 2rem .5rem }
.spot-head { display: flex; align-items: end; justify-content: space-between; gap: 1rem; margin-bottom: .6rem }
h2 { font-family: var(--display); font-size: clamp(1.5rem, 3vw, 2rem); line-height: 1.1; margin: 0; letter-spacing: -.015em }
.sub { margin: .25rem 0 0; color: var(--muted); font-size: .95rem }
.arrows { display: flex; gap: .4rem; flex: none }
.arrows button, #top { width: 2.6rem; height: 2.6rem; border-radius: 50%; border: 1px solid var(--line); background: var(--surface); color: var(--ink); font-size: 1.1rem; cursor: pointer; box-shadow: var(--shadow) }
.rail { display: flex; gap: .9rem; overflow-x: auto; scroll-snap-type: x mandatory; padding: .6rem 2px 1.2rem; margin-inline: -2px; scrollbar-width: thin; overscroll-behavior-x: contain }
.rcard { flex: 0 0 min(76vw, 250px); scroll-snap-align: start; text-decoration: none; color: var(--ink); border-radius: 18px; padding: 1rem 1.05rem 1.05rem; border: 1px solid color-mix(in srgb, var(--c) 35%, var(--line));
  background: linear-gradient(160deg, color-mix(in srgb, var(--c) 17%, var(--surface)), var(--surface) 70%); box-shadow: var(--shadow); display: flex; flex-direction: column; gap: .3rem; min-height: 9.5rem; transition: transform .18s ease, box-shadow .18s ease }
.rcard:hover { transform: translateY(-4px); box-shadow: var(--shadow-up) }
.rcard .t { font-size: .88rem; color: var(--muted); font-weight: 600 }
.rcard .m { font-family: var(--display); font-weight: 700; font-size: 1.25rem; line-height: 1.15; overflow-wrap: anywhere }
.rcard .g { margin-top: auto; font-size: .85rem; color: var(--muted) }
.lab { display: inline-flex; align-items: center; gap: .4rem; font-size: .82rem; font-weight: 600; color: var(--c) }
.lab i { width: .6rem; height: .6rem; border-radius: 50%; background: var(--c) }

/* sticky search and filters */
.controls { position: sticky; top: env(safe-area-inset-top, 0px); z-index: 10; padding-block: .7rem; border-block: 1px solid var(--line);
  background: color-mix(in srgb, var(--bg) 86%, transparent); -webkit-backdrop-filter: blur(12px); backdrop-filter: blur(12px) }
.controls .wrap { display: flex; gap: .6rem; align-items: center }
#q { flex: 0 1 19rem; min-width: 9rem; font: inherit; padding: .5rem .85rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink) }
.chips { display: flex; gap: .35rem; overflow-x: auto; scrollbar-width: none; flex: 1 1 auto; min-width: 0; padding: 2px }
.chips::-webkit-scrollbar { display: none }
.chips button { flex: none; font: inherit; font-size: .9rem; padding: .4rem .8rem; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); color: var(--ink); cursor: pointer; display: inline-flex; align-items: center; gap: .4rem }
.chips button i { width: .55rem; height: .55rem; border-radius: 50%; background: var(--c) }
.chips button[aria-pressed="true"] { background: var(--ink); color: var(--bg); border-color: var(--ink) }
#count { flex: none; font-size: .82rem; color: var(--muted); font-family: var(--mono) }

/* board: side list + tiles */
.board { display: grid; grid-template-columns: 13.5rem minmax(0, 1fr); gap: 2.5rem; padding-block: 1.5rem 3rem; align-items: start }
.toc { position: sticky; top: 5.2rem; display: grid; gap: .15rem; font-size: .93rem }
.toc p { margin: 0 0 .4rem; font-family: var(--mono); font-size: .74rem; letter-spacing: .1em; text-transform: uppercase; color: var(--muted) }
.toc a { display: flex; justify-content: space-between; gap: .5rem; padding: .42rem .7rem; border-radius: 10px; color: var(--muted); text-decoration: none; border-left: 3px solid transparent }
.toc a span { font-family: var(--mono); font-size: .78rem }
.toc a:hover { color: var(--ink); background: color-mix(in srgb, var(--surface) 70%, transparent) }
.toc a.on { color: var(--ink); font-weight: 600; background: var(--surface); border-left-color: var(--accent); box-shadow: var(--shadow) }
.howto { display: flex; flex-wrap: wrap; align-items: center; gap: .4rem 1.1rem; margin: 0 0 .5rem; padding: .7rem 1rem; border: 1px dashed var(--line); border-radius: 14px; font-size: .88rem; color: var(--muted) }
.howto b { color: var(--ink) }
.howto .demo { display: inline-block; width: 4.2rem; vertical-align: middle; margin-right: .35rem; --lc: var(--accent) }
section.group { scroll-margin-top: 5rem; padding-top: 2rem }
.ghead { display: flex; align-items: baseline; gap: .8rem; flex-wrap: wrap; margin-bottom: 1rem; padding-bottom: .6rem; border-bottom: 2px solid var(--ink) }
.gnum { font-family: var(--mono); font-size: .85rem; color: var(--muted) }
.gmeta { margin-left: auto; font-size: .85rem; color: var(--muted) }
.grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(285px, 1fr)); gap: 1rem }

.tile { position: relative; overflow: hidden; display: flex; flex-direction: column; gap: .55rem; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; padding: 1.25rem 1.15rem 1rem;
  box-shadow: var(--shadow); scroll-margin-top: 5.5rem; transition: transform .18s ease, box-shadow .18s ease, opacity .5s ease }
.tile::before { content: ""; position: absolute; inset: 0 0 auto 0; height: 6px; background: var(--c) }
.tile.v-tie::before { background: repeating-linear-gradient(135deg, var(--c) 0 7px, color-mix(in srgb, var(--c) 22%, transparent) 7px 14px) }
.tile.v-only_entry::before, .tile.unchecked::before { background: color-mix(in srgb, var(--c) 40%, transparent) }
.tile:hover { transform: translateY(-3px); box-shadow: var(--shadow-up) }
.tile:target { outline: 3px solid var(--accent); outline-offset: 2px }
.thead { display: flex; justify-content: space-between; align-items: start; gap: .6rem }
.tile h3 { margin: 0; font-size: .95rem; font-weight: 600; color: var(--muted); line-height: 1.3 }
.badge { flex: none; font-size: .76rem; font-weight: 600; padding: .16rem .55rem; border-radius: 999px; white-space: nowrap; color: var(--b); background: color-mix(in srgb, var(--b) 13%, transparent) }
.badge.clear { --b: var(--ok) } .badge.tie { --b: var(--warn) } .badge.only_entry, .badge.off { --b: var(--off) } .badge.old { --b: var(--warn); outline: 1px dashed var(--warn) }
.model { display: block; font-family: var(--display); font-weight: 700; font-size: 1.5rem; line-height: 1.12; letter-spacing: -.01em; overflow-wrap: anywhere; margin-top: .1rem }
.why { margin: 0; font-size: .9rem; color: var(--muted) }
ul.labs { list-style: none; margin: .35rem 0 0; padding: .8rem 0 0; border-top: 1px solid var(--line); display: grid; gap: .6rem }
ul.labs li { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: .2rem .6rem; font-size: .84rem; color: var(--muted); --lc: var(--c) }
ul.labs li.win { color: var(--ink) } ul.labs li.win .nm { font-weight: 600 }
ul.labs .nm { overflow-wrap: anywhere } ul.labs .nm b { color: var(--c); font-weight: 600 }
ul.labs .s { font-family: var(--mono); font-variant-numeric: tabular-nums }
.track { grid-column: 1 / -1; position: relative; height: 10px; border-radius: 5px; background: color-mix(in srgb, var(--line) 55%, transparent) }
.track::after { content: ""; position: absolute; top: -4px; bottom: -4px; left: var(--cut, -10%); border-left: 1.5px dashed var(--muted) }
.rng { position: absolute; top: 3px; height: 4px; border-radius: 2px; background: var(--lc); opacity: .5; transform-origin: left center; transition: transform .7s cubic-bezier(.2,.7,.2,1) .15s }
.pt { position: absolute; top: 0; width: 10px; height: 10px; margin-left: -5px; border-radius: 50%; background: var(--lc); box-shadow: 0 0 0 2px var(--surface) }
.none { font-style: italic }
details { font-size: .84rem; color: var(--muted); margin-top: auto; padding-top: .3rem }
summary { cursor: pointer; color: var(--accent); font-weight: 600; width: fit-content; padding-block: .25rem }
details p { margin: .35rem 0 0 }
.src { font-family: var(--mono); font-size: .74rem; overflow-wrap: anywhere }
.js .tile.wait { opacity: 0; transform: translateY(16px) } .js .tile.wait .rng { transform: scaleX(0) }
.empty { padding: 2rem 0; color: var(--muted) }

.changes { margin-top: 2.5rem; padding: 1.25rem 1.3rem; background: var(--surface); border: 1px solid var(--line); border-radius: 18px; box-shadow: var(--shadow); scroll-margin-top: 5.5rem }
.changes ul { margin: .6rem 0 0; padding-left: 1.1rem } .changes li { margin-bottom: .3rem }
.about { border-top: 1px solid var(--line); padding-block: 2.25rem 4rem }
.about h2 { font-size: 1.2rem }
.about .cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 1.5rem 2.5rem }
.about ul { margin: .4rem 0 0; padding-left: 1.1rem } .about li { margin-bottom: .35rem; max-width: 58ch; color: var(--muted) }
code { font-family: var(--mono); font-size: .9em }
#top { position: fixed; right: max(18px, env(safe-area-inset-right, 0px)); bottom: 18px; z-index: 15; opacity: 0; pointer-events: none; transition: opacity .2s }
#top.show { opacity: 1; pointer-events: auto }

@media (max-width: 980px) {
  .hero { padding-block: 2rem 1.75rem } .hero .wrap { grid-template-columns: minmax(0, 1fr) }
  .board { grid-template-columns: minmax(0, 1fr); gap: 0; padding-top: 1rem }
  .toc { position: static; display: flex; overflow-x: auto; gap: .4rem; scrollbar-width: none; padding-bottom: .4rem }
  .toc p { display: none } .toc a { flex: none; border: 1px solid var(--line); border-radius: 999px; background: var(--surface); padding: .35rem .8rem }
  .toc a.on { border-color: var(--accent) }
}
@media (max-width: 620px) {
  .controls .wrap { flex-wrap: wrap } #q { flex: 1 1 12rem } .chips { flex: 1 1 100%; order: 3 }
  .arrows { display: none } .gmeta { margin-left: 0; flex-basis: 100% }
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto } .pulse { animation: none }
  .tile, .rcard, .rng { transition: none } .js .tile.wait { opacity: 1; transform: none } .js .tile.wait .rng { transform: none }
}
"""

JS = """
(function () {
  var $ = function (s) { return [].slice.call(document.querySelectorAll(s)); };
  var q = document.getElementById('q'), tiles = $('.tile'), lab = 'all', chips = $('.chips button'), count = document.getElementById('count');
  function paint() {
    var text = q.value.trim().toLowerCase(), shown = 0;
    tiles.forEach(function (r) {
      var ok = (lab === 'all' || r.dataset.pick === lab) && (!text || r.dataset.text.indexOf(text) !== -1);
      r.hidden = !ok; if (ok) shown++;
    });
    $('section.group').forEach(function (s) { s.hidden = !s.querySelector('.tile:not([hidden])'); });
    document.getElementById('none').hidden = shown !== 0;
    count.textContent = shown + ' of ' + tiles.length;
  }
  q.addEventListener('input', paint);
  chips.forEach(function (b) { b.addEventListener('click', function () {
    lab = b.dataset.lab; chips.forEach(function (c) { c.setAttribute('aria-pressed', String(c === b)); }); paint(); }); });
  paint();

  /* tiles rise in as they enter the screen; without this script they are simply visible */
  if ('IntersectionObserver' in window) {
    document.documentElement.classList.add('js');
    var io = new IntersectionObserver(function (es) { es.forEach(function (en) {
      if (en.isIntersecting) { en.target.classList.remove('wait'); io.unobserve(en.target); } }); }, { rootMargin: '0px 0px -6% 0px' });
    tiles.forEach(function (t) { t.classList.add('wait'); io.observe(t); });
  }

  /* reading bar, side list highlight, back to top */
  var bar = document.getElementById('bar'), top = document.getElementById('top'), links = $('.toc a'), ticking = false;
  var marks = links.map(function (a) { return document.getElementById(a.getAttribute('href').slice(1)); });
  function onScroll() {
    ticking = false;
    var d = document.documentElement, max = d.scrollHeight - innerHeight;
    bar.style.width = (max > 0 ? 100 * scrollY / max : 0) + '%';
    top.classList.toggle('show', scrollY > 900);
    var cur = -1;
    marks.forEach(function (m, i) { if (m && !m.hidden && m.getBoundingClientRect().top < 160) cur = i; });
    links.forEach(function (a, i) { a.classList.toggle('on', i === cur); });
  }
  addEventListener('scroll', function () { if (!ticking) { ticking = true; requestAnimationFrame(onScroll); } }, { passive: true });
  onScroll();
  top.addEventListener('click', function () { scrollTo({ top: 0, behavior: 'smooth' }); });

  var rail = document.querySelector('.rail');
  $('.arrows button').forEach(function (b) { b.addEventListener('click', function () {
    rail.scrollBy({ left: Number(b.dataset.dir) * rail.clientWidth * 0.8, behavior: 'smooth' }); }); });

  /* the board is checked at 05:17 and 17:17 UTC */
  var nx = document.getElementById('next');
  function tick() {
    var n = new Date(), best = null;
    [0, 1].forEach(function (d) { [5, 17].forEach(function (h) {
      var t = Date.UTC(n.getUTCFullYear(), n.getUTCMonth(), n.getUTCDate() + d, h, 17);
      if (t > n && (best === null || t < best)) best = t; }); });
    var m = Math.round((best - n) / 60000), h = Math.floor(m / 60);
    nx.textContent = 'in about ' + (h ? h + ' h ' : '') + (m % 60) + ' min';
  }
  if (nx) { tick(); setInterval(tick, 60000); }
})();
"""

BADGE = {"clear": "✓ Clear lead", "tie": "≈ Too close to call", "only_entry": "One lab only"}
ICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='7' fill='%23141a2b'/%3E"
        "%3Crect x='6' y='8' width='20' height='4' rx='2' fill='%2374a9ff'/%3E%3Crect x='6' y='14' width='14' height='4' rx='2' fill='%234fcfb2'/%3E"
        "%3Crect x='6' y='20' width='9' height='4' rx='2' fill='%23f0906a'/%3E%3C/svg%3E")


def gap_text(t, gap):
    """A gap in words. Ratings are whole points; the agent board is a small decimal with no unit."""
    if abs(t["winner"]["score"]) < 20:
        return f"{gap:.3f}"
    if gap < 1:
        return "less than 1 point"
    return f"{gap:.0f} points"


def why_text(data, t):
    if t["verdict"] == "only_entry":
        missing = [lab_name(data, lab) for lab in LABS if not t["labs"][lab]]
        return " and ".join(missing) + (" have" if len(missing) > 1 else " has") + " no entry on this board."
    second = max((lab for lab in LABS if t["labs"][lab] and lab != t["winner"]["lab"]), key=lambda lab: t["labs"][lab]["score"])
    gap = gap_text(t, t["gap_to_next"])
    if t["verdict"] == "clear":
        return f"Ahead of {lab_name(data, second)} by {gap}."
    return f"Ahead by {gap}. " + " and ".join(lab_name(data, x) for x in t["tied_with"]) + (" are" if len(t["tied_with"]) > 1 else " is") + " within range."


def scale(t):
    labs = [v for v in t["labs"].values() if v]
    lo, hi = min(v["ci_low"] for v in labs), max(v["ci_high"] for v in labs)
    span = (hi - lo) or 1.0
    return lambda v: 4 + 92 * (v - lo) / span


def track_html(x, v):
    """One lab's range on the task's shared scale: the bar is the range, the dot is the score."""
    a, b = x(v["ci_low"]), x(v["ci_high"])
    return (f'<span class="track" aria-hidden="true"><span class="rng" style="left:{a:.1f}%;width:{max(b - a, 1.5):.1f}%"></span>'
            f'<span class="pt" style="left:{x(v["score"]):.1f}%"></span></span>')


def tile_html(data, t):
    src = t["source"]
    src_line = f"Arena · {e(src['config'])} / {e(src['category'])}"
    if t["status"] != "ok":
        return (f'<article class="tile unchecked" id="{e(t["id"])}" data-pick="unchecked" data-text="{e((t["label"] + " " + t["what"]).lower())}">'
                f'<div class="thead"><h3>{e(t["label"])}</h3><span class="badge off">Not checked</span></div>'
                f'<strong class="model">No answer yet</strong><p class="why">{e(t["reason"] or "")}</p>'
                f'<details><summary>Details</summary><p>{e(t["what"])}</p><p class="src">{src_line}</p></details></article>')
    w = t["winner"]
    pick = "tie" if t["verdict"] == "tie" else w["lab"]
    x = scale(t)
    order = sorted((lab for lab in LABS if t["labs"][lab]), key=lambda lab: -t["labs"][lab]["score"]) + [lab for lab in LABS if not t["labs"][lab]]
    items = []
    for lab in order:
        v = t["labs"][lab]
        if v:
            win = " win" if lab == w["lab"] else ""
            items.append(f'<li class="{lab}{win}"><span class="nm"><b>{e(lab_name(data, lab))}</b> {e(v["model"])}</span>'
                         f'<span class="s" title="Range {num(v["ci_low"])} to {num(v["ci_high"])}">{num(v["score"])}</span>{track_html(x, v)}</li>')
        else:
            items.append(f'<li class="{lab}"><span class="nm"><b>{e(lab_name(data, lab))}</b> <span class="none">no entry on this board</span></span><span class="s"></span></li>')
    text = " ".join([t["label"], t["what"], w["model"], lab_name(data, w["lab"]), src["category"]] + [t["labs"][lab]["model"] for lab in LABS if t["labs"][lab]]).lower()
    old = '<span class="badge old">Old data</span>' if src["stale"] else ""
    votes = f' {w["votes"]:,} votes behind the leading score.' if w.get("votes") and abs(w["score"]) >= 20 else ""
    return (f'<article class="tile {w["lab"]} v-{t["verdict"]}" id="{e(t["id"])}" data-pick="{pick}" data-text="{e(text)}">'
            f'<div class="thead"><h3>{e(t["label"])}</h3><span class="badge {t["verdict"]}">{BADGE[t["verdict"]]}</span></div>'
            f'<div><span class="lab"><i></i>{e(lab_name(data, w["lab"]))}</span><strong class="model">{e(w["model"])}</strong></div>'
            f'<p class="why">{e(why_text(data, t))}</p>{old}'
            f'<ul class="labs" style="--cut:{x(w["ci_low"]):.1f}%">{"".join(items)}</ul>'
            f'<details><summary>Details</summary><p>{e(t["what"])}</p><p>{e(position_text(data, t))}{votes}</p>'
            f'<p class="src">{src_line} · published {e(src["published"])} · {src["models_ranked"]} models ranked</p></details></article>')


def rail_card(data, t):
    w = t["winner"]
    return (f'<a class="rcard {w["lab"]}" href="#{e(t["id"])}"><span class="lab"><i></i>{e(lab_name(data, w["lab"]))}</span>'
            f'<span class="m">{e(w["model"])}</span><span class="t">{e(t["label"])}</span><span class="g">{e(why_text(data, t))}</span></a>')


def page(data, full=True, site_url=""):
    s = data["summary"]
    ok = [t for t in data["tasks"] if t["status"] == "ok"]
    clear = [t for t in ok if t["verdict"] == "clear"]
    one = [t for t in ok if t["verdict"] == "only_entry"]
    dates = sorted({t["source"]["published"] for t in ok})
    pub = dates[0] if len(dates) == 1 else f"{dates[0]} to {dates[-1]}"
    n_clear = {lab: sum(1 for t in clear if t["winner"]["lab"] == lab) for lab in LABS}

    split = "".join(f'<span class="{lab}" style="flex:{n_clear[lab]}"></span>' for lab in LABS if n_clear[lab])
    key = "".join(f'<li class="{lab}"><i></i><b>{n_clear[lab]}</b> {e(lab_name(data, lab))} clear</li>' for lab in LABS)
    if s["ties"]:
        split += f'<span class="tie" style="flex:{s["ties"]}"></span>'
    key += f'<li class="tie"><i></i><b>{s["ties"]}</b> too close to call</li>'
    if one:
        split += f'<span class="one" style="flex:{len(one)}"></span>'
        key += f'<li class="one"><i></i><b>{len(one)}</b> one lab only</li>'
    if s["unchecked"]:
        key += f'<li class="one"><i></i><b>{s["unchecked"]}</b> not checked</li>'
    split_label = (", ".join(f"{lab_name(data, lab)} {n_clear[lab]} clear leads" for lab in LABS)
                   + f", {s['ties']} too close to call, {len(one)} with one lab only")

    groups, toc = [], []
    for i, g in enumerate(data["groups"], 1):
        rows = [t for t in data["tasks"] if t["group"] == g["id"]]
        if not rows:
            continue
        nc = sum(1 for t in rows if t["status"] == "ok" and t["verdict"] == "clear")
        meta = f'{len(rows)} tasks · ' + (f'{nc} clear lead{"" if nc == 1 else "s"}' if nc else "no clear lead")
        groups.append(f'<section class="group" id="group-{e(g["id"])}"><div class="ghead"><span class="gnum">{i:02d}</span><h2>{e(g["label"])}</h2>'
                      f'<span class="gmeta">{meta}</span></div><div class="grid">{"".join(tile_html(data, t) for t in rows)}</div></section>')
        toc.append(f'<a href="#group-{e(g["id"])}">{e(g["label"])}<span>{len(rows)}</span></a>')
    toc.append('<a href="#changes">What changed<span>log</span></a>')

    rail = ""
    if clear:
        rail = (f'<section class="spot"><div class="wrap"><div class="spot-head"><div><h2>Where the lead is real</h2>'
                f'<p class="sub">{len(clear)} tasks have a clear leader today. Swipe, or tap one to jump to it.</p></div>'
                f'<div class="arrows"><button type="button" data-dir="-1" aria-label="Scroll back">←</button>'
                f'<button type="button" data-dir="1" aria-label="Scroll forward">→</button></div></div>'
                f'<div class="rail" tabindex="0" aria-label="Tasks with a clear leader">{"".join(rail_card(data, t) for t in clear)}</div></div></section>')

    link = (lambda f: f'<a href="{f}"><code>/{f}</code></a>') if full else (lambda f: f'<code>/{f}</code>')
    if data["changes"]:
        li = "".join(f'<li>{e(c["date"][:10])}: {e(c["label"])}: {e(str(c["from"].get("model")))} ({e(str(c["from"].get("verdict")))}) → '
                     f'{e(str(c["to"].get("model")))} ({e(str(c["to"].get("verdict")))})</li>' for c in data["changes"][:12])
        changes = f'<ul>{li}</ul>'
    else:
        changes = '<p class="sub">No lead has changed hands yet. When one does, it is listed here with the date.</p>'

    desc = (f"Google, OpenAI and Anthropic compared on {s['tasks']} kinds of work. {s['ties']} are too close to call. "
            "A winner is named only when the lead is real. Checked every 12 hours.")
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
<header class="hero"><div class="wrap">
<div>
<p class="eyebrow"><span class="pulse"></span>Model Board · checked every 12 hours</p>
<h1>Which AI model is best for what</h1>
<p class="lede">Google, OpenAI and Anthropic, compared on {s["tasks"]} kinds of work. A winner is named only when the lead is real.</p>
<ul class="facts"><li>Updated <b>{e(data["updated_at"][:10])}</b></li><li>Next check <b id="next">within 12 hours</b></li>
<li>Source <b><a href="{e(data["source"]["url"])}">Arena dataset</a></b>, boards from {e(pub)}</li></ul>
</div>
<div class="stat">
<span class="big">{s["ties"]} <small>of {s["tasks"]}</small></span>
<p class="cap">tasks are too close to call.</p>
<div class="split" role="img" aria-label="{e(split_label)}">{split}</div>
<ul class="key">{key}</ul>
</div>
</div></header>
{rail}
<div class="controls"><div class="wrap">
<input id="q" type="search" placeholder="Find a task or model: math, design, pitch…" aria-label="Find a task or a model">
<div class="chips" role="group" aria-label="Show tasks led by">
<button type="button" data-lab="all" aria-pressed="true">All</button>
<button type="button" class="google" data-lab="google" aria-pressed="false"><i></i>Google</button>
<button type="button" class="openai" data-lab="openai" aria-pressed="false"><i></i>OpenAI</button>
<button type="button" class="anthropic" data-lab="anthropic" aria-pressed="false"><i></i>Anthropic</button>
<button type="button" data-lab="tie" aria-pressed="false">≈ Too close to call</button>
</div><span id="count"></span>
</div></div>
<div class="wrap board">
<nav class="toc" aria-label="Sections"><p>Jump to</p>{"".join(toc)}</nav>
<main>
<p class="howto"><b>How to read a tile</b>
<span><span class="track demo"><span class="rng" style="left:15%;width:70%"></span><span class="pt" style="left:50%"></span></span>dot is the score, bar is how unsure it is</span>
<span>dashed line is the leader's low end. A bar that reaches it means a tie.</span></p>
{"".join(groups)}
<p class="empty" id="none" hidden>No task matches. Clear the search box or pick All.</p>
<section class="changes" id="changes"><h2>What changed</h2>{changes}</section>
</main>
</div>
<footer class="about"><div class="wrap"><div class="cols">
<div><h2>How the winner is picked</h2><ul>
<li>Each lab's highest-scoring model on the Arena board for that task.</li>
<li>The highest of the three is the leader.</li>
<li>If another lab's range reaches the leader's range, the tile says too close to call.</li>
<li>A board older than 45 days is marked old data.</li>
</ul></div>
<div><h2>Limits</h2><ul>
<li>Arena scores are votes on which answer people preferred. They are not accuracy tests.</li>
<li>Only three labs are compared. Details on each tile says where the leader sits among all labs.</li>
<li>Names such as (High) are the thinking setting Arena tested.</li>
<li>Data: Arena Leaderboard Dataset, {e(data["source"]["license"])}.</li>
</ul></div>
<div><h2>For LLMs and scripts</h2><ul>
<li>{link("best.json")} every task, score, range and source.</li>
<li>{link("best.md")} the same as Markdown tables.</li>
<li>{link("llms.txt")} a short guide to both.</li>
</ul></div>
</div></div></footer>
<button type="button" id="top" aria-label="Back to top">↑</button>
<script>{JS}</script>
"""
    if not full:
        return '<meta name="claude:viewport-fit-sides" content="cover">\n' + head + body
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
            + head + "</head><body>\n" + body + "</body></html>\n")
