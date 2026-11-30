// Types, lab styling, and the adapter that turns the live pipeline files into what the board draws.
// There is no sample data here: everything comes from /best.json and /status.json, which build.py
// writes twice a day.

export type LabId = 'Google' | 'Anthropic' | 'OpenAI';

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
  /** Where the leader sits among every lab on the source board, not only these three. */
  allLabsPosition: number | null;
  allLabsTop: string | null;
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

export const LAB_META: Record<
  LabId,
  {
    name: LabId;
    textClass: string;
    barClass: string;
    dotClass: string;
    ringClass: string;
    softBgClass: string;
  }
> = {
  Google: {
    name: 'Google',
    textClass: 'text-blue-700',
    barClass: 'bg-blue-600',
    dotClass: 'bg-blue-600',
    ringClass: 'ring-blue-600/25',
    softBgClass: 'bg-blue-50/70',
  },
  Anthropic: {
    name: 'Anthropic',
    textClass: 'text-amber-800',
    barClass: 'bg-amber-700',
    dotClass: 'bg-amber-700',
    ringClass: 'ring-amber-700/25',
    softBgClass: 'bg-amber-50/70',
  },
  OpenAI: {
    name: 'OpenAI',
    textClass: 'text-teal-800',
    barClass: 'bg-teal-700',
    dotClass: 'bg-teal-700',
    ringClass: 'ring-teal-700/25',
    softBgClass: 'bg-teal-50/70',
  },
};

const LAB_BY_KEY: Record<string, LabId> = { google: 'Google', anthropic: 'Anthropic', openai: 'OpenAI' };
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
interface RawLab { model: string; score: number; ci_low: number; ci_high: number; votes: number | null }
interface RawTask {
  id: string; label: string; group: string; what: string; status: string; reason: string | null;
  verdict: 'clear' | 'tie' | 'only_entry' | null;
  labs: Record<string, RawLab | null>;
  all_labs_position: number | null;
  all_labs_top: { model: string; organization: string } | null;
  source: { config: string; category: string; published: string | null; models_ranked: number | null; stale: boolean | null };
}
export interface RawBoard {
  updated_at: string;
  tracking_since?: string;
  source: { name: string; url: string; license: string };
  groups: { id: string; label: string }[];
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
    const entries: ModelEntry[] = [];
    for (const [key, v] of Object.entries(t.labs)) {
      const lab = LAB_BY_KEY[key];
      if (!lab || !v) continue;
      entries.push({ lab, ...splitModel(v.model), score: v.score, low: v.ci_low, high: v.ci_high, votes: v.votes });
    }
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
      allLabsPosition: t.all_labs_position,
      allLabsTop: t.all_labs_top ? `${t.all_labs_top.model} (${t.all_labs_top.organization})` : null,
      pipelineVerdict: t.verdict,
      changedOn: changed ? formatDay(changed.date) : null,
    });
  }

  const days = raw.tasks.map((t) => t.source.published).filter((d): d is string => Boolean(d)).sort();
  const publishedRange = days.length === 0 ? 'unknown' : days[0] === days[days.length - 1] ? formatDay(days[0]) : `${formatDay(days[0])} to ${formatDay(days[days.length - 1])}`;

  return {
    tasks,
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
