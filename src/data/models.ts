// Types, lab styling, and the adapter that turns the live pipeline files into what the board draws.
// There is no sample data here: everything comes from /best.json and /status.json, which build.py
// writes twice a day.

/** A lab's display name, as best.json gives it. Any lab on a board can appear; there is no fixed set. */
export type LabId = string;

/** 'All', or the id of a user type from best.json `audiences`. */
export type RoleId = string;

/** 'elo' = Arena score from preference votes. 'ips' = Agent Arena IPS score (a small decimal). */
export type Unit = 'elo' | 'ips';

export interface ModelEntry {
  lab: LabId;
  model: string;
  setting?: string;
  score: number;
  low: number;
  high: number;
  votes: number | null;
}

export interface TaskBenchmark {
  id: string;
  title: string;
  category: string;
  roles: string[];
  summary: string;
  board: string;
  publishedDate: string;
  unit: Unit;
  modelsRanked: number;
  entries: ModelEntry[];
  stale: boolean;
  /** How many labs the source board ranks. The card shows the top three of them. */
  labsRanked: number;
  /** Labs ranked fourth or lower whose range still reaches the leader's. They make a result too close to call. */
  alsoInRange: { lab: LabId; model: string; rank: number }[];
  /** The highest upper bound among every lab except the leader, including labs outside the top three. */
  nextHigh: number | null;
  /** The verdict the pipeline reached, kept so the page can be checked against it. */
  pipelineVerdict: 'clear' | 'tie' | 'only_entry';
  /** When this task's result last changed, if a change has been logged. */
  changedOn: string | null;
}

export interface RoleOption {
  id: RoleId;
  label: string;
  note?: string;
}

export interface BoardData {
  tasks: TaskBenchmark[];
  roles: RoleOption[];
  unchecked: { id: string; title: string; reason: string }[];
  /** Labs that reach a top three or a tie somewhere on the board. */
  labCount: number;
  updatedOn: string;
  trackingSince: string;
  publishedRange: string;
  sourceName: string;
  sourceUrl: string;
  license: string;
}

export interface BoardStatus {
  checkedAt: string;
  result: string;
}

export interface LabStyle {
  textClass: string;
  barClass: string;
}

/* Any lab can appear. The three best-known keep the colours they had; the rest take the next free
   colour, in order of how often they reach a top three, so two labs on one card rarely look alike.
   Green and amber are left out: the plot uses them for the gap and the overlap. */
const FIXED_STYLES: Record<string, LabStyle> = {
  Google: { textClass: 'text-blue-700', barClass: 'bg-blue-600' },
  Anthropic: { textClass: 'text-orange-800', barClass: 'bg-orange-700' },
  OpenAI: { textClass: 'text-teal-800', barClass: 'bg-teal-700' },
};
const PALETTE: LabStyle[] = [
  { textClass: 'text-violet-700', barClass: 'bg-violet-600' },
  { textClass: 'text-rose-700', barClass: 'bg-rose-600' },
  { textClass: 'text-cyan-800', barClass: 'bg-cyan-700' },
  { textClass: 'text-fuchsia-700', barClass: 'bg-fuchsia-600' },
  { textClass: 'text-indigo-700', barClass: 'bg-indigo-600' },
  { textClass: 'text-pink-700', barClass: 'bg-pink-600' },
  { textClass: 'text-sky-800', barClass: 'bg-sky-700' },
  { textClass: 'text-purple-800', barClass: 'bg-purple-700' },
  { textClass: 'text-red-800', barClass: 'bg-red-700' },
  { textClass: 'text-stone-700', barClass: 'bg-stone-600' },
];
const FALLBACK_STYLE: LabStyle = { textClass: 'text-slate-700', barClass: 'bg-slate-600' };
let labStyles: Record<string, LabStyle> = { ...FIXED_STYLES };

/** Colour for a lab's name and its mark on the plot. */
export function labMeta(lab: LabId): LabStyle {
  return labStyles[lab] ?? FALLBACK_STYLE;
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "2026-11-22" or an ISO timestamp -> "22 Nov 2026" */
export function formatDay(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-');
  return `${Number(d)} ${MONTHS[Number(m) - 1]} ${y}`;
}

/** "Gemini 4 Carbon (High)" -> model + the thinking setting Arena tested. Other brackets stay in the name. */
export function splitModel(name: string): { model: string; setting?: string } {
  const m = /^(.*\S)\s*\((x?high|max|low|medium|minimal|none)\)$/i.exec(name);
  return m ? { model: m[1], setting: m[2] } : { model: name };
}

/* The shape of /best.json, as written by build.py. Only the fields the page reads. */
interface RawLab { rank: number; lab: string; lab_name: string; model: string; score: number; ci_low: number; ci_high: number; votes: number | null }
interface RawTask {
  id: string; label: string; group: string; what: string; status: string; reason: string | null;
  verdict: 'clear' | 'tie' | 'only_entry' | null;
  top: RawLab[];
  also_in_range: RawLab[];
  labs_ranked: number | null;
  next_high: number | null;
  source: { config: string; category: string; published: string | null; models_ranked: number | null; stale: boolean | null };
}
export interface RawBoard {
  updated_at: string;
  tracking_since?: string;
  source: { name: string; url: string; license: string };
  groups: { id: string; label: string }[];
  labs?: Record<string, { name: string; top3: number }>;
  audiences?: { id: string; label: string; note?: string; tasks: string[] }[];
  tasks: RawTask[];
  changes?: { date: string; task: string }[];
}

export function adaptBoard(raw: RawBoard): BoardData {
  const groupLabel = new Map(raw.groups.map((g) => [g.id, g.label]));
  const audiences = raw.audiences ?? [];
  const tasks: TaskBenchmark[] = [];
  const unchecked: BoardData['unchecked'] = [];

  for (const t of raw.tasks) {
    const entries: ModelEntry[] = (t.top ?? []).map((v) => ({
      lab: v.lab_name, ...splitModel(v.model), score: v.score, low: v.ci_low, high: v.ci_high, votes: v.votes,
    }));
    if (t.status !== 'ok' || !t.verdict || entries.length === 0 || !t.source.published) {
      unchecked.push({ id: t.id, title: t.label, reason: t.reason ?? 'The source could not be read on the last check.' });
      continue;
    }
    const changed = (raw.changes ?? []).find((c) => c.task === t.id);
    tasks.push({
      id: t.id,
      title: t.label,
      category: groupLabel.get(t.group) ?? t.group,
      roles: audiences.filter((a) => a.tasks.includes(t.id)).map((a) => a.id),
      summary: t.what,
      board: `Arena · ${t.source.config} / ${t.source.category}`,
      publishedDate: formatDay(t.source.published),
      unit: t.source.config.startsWith('agent') ? 'ips' : 'elo',
      modelsRanked: t.source.models_ranked ?? 0,
      entries,
      stale: Boolean(t.source.stale),
      labsRanked: t.labs_ranked ?? entries.length,
      alsoInRange: (t.also_in_range ?? []).map((v) => ({ lab: v.lab_name, model: v.model, rank: v.rank })),
      nextHigh: t.next_high,
      pipelineVerdict: t.verdict,
      changedOn: changed ? formatDay(changed.date) : null,
    });
  }

  // Colours: fixed for the three long-standing labs, then the palette in order of top-three appearances.
  const seen = new Map<string, number>();
  for (const task of tasks) for (const en of task.entries) seen.set(en.lab, (seen.get(en.lab) ?? 0) + 1);
  for (const task of tasks) for (const en of task.alsoInRange) if (!seen.has(en.lab)) seen.set(en.lab, 0);
  labStyles = { ...FIXED_STYLES };
  [...seen.entries()]
    .filter(([lab]) => !FIXED_STYLES[lab])
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .forEach(([lab], i) => { labStyles[lab] = i < PALETTE.length ? PALETTE[i] : FALLBACK_STYLE; });

  const days = raw.tasks.map((t) => t.source.published).filter((d): d is string => Boolean(d)).sort();
  const publishedRange = days.length === 0 ? 'unknown' : days[0] === days[days.length - 1] ? formatDay(days[0]) : `${formatDay(days[0])} to ${formatDay(days[days.length - 1])}`;

  return {
    tasks,
    labCount: seen.size,
    roles: [{ id: 'All', label: 'All roles' }, ...audiences.map((a) => ({ id: a.id, label: a.label, note: a.note }))],
    unchecked,
    updatedOn: formatDay(raw.updated_at),
    trackingSince: formatDay(raw.tracking_since ?? raw.updated_at),
    publishedRange,
    sourceName: raw.source.name,
    sourceUrl: raw.source.url,
    license: raw.source.license,
  };
}

/** Reads the live files. status.json is optional: the board still draws without it. */
export async function loadBoard(): Promise<{ board: BoardData; status: BoardStatus | null }> {
  const res = await fetch('/best.json', { cache: 'no-store' });
  if (!res.ok) throw new Error(`/best.json answered ${res.status}`);
  const board = adaptBoard((await res.json()) as RawBoard);
  if (board.tasks.length === 0) throw new Error('/best.json holds no readable tasks');
  let status: BoardStatus | null = null;
  try {
    const s = await fetch('/status.json', { cache: 'no-store' });
    if (s.ok) {
      const j = (await s.json()) as { checked_at?: string; result?: string };
      if (j.checked_at) status = { checkedAt: j.checked_at, result: j.result ?? '' };
    }
  } catch {
    status = null;
  }
  return { board, status };
}
