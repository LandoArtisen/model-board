import type { LabId, ModelEntry, RoleId, TaskBenchmark, Unit } from '../data/models';

export type OutcomeKind = 'clear-lead' | 'too-close' | 'one-lab';

export interface EvaluatedTask {
  task: TaskBenchmark;
  outcome: OutcomeKind;
  sortedEntries: ModelEntry[];
  leader: ModelEntry;
  runnerUp: ModelEntry | null;
  /** The other lab whose range reaches highest. It, not the runner-up on score, decides how wide the gap is. */
  nearest: ModelEntry | null;
  contenders: ModelEntry[];
  scoreGap: number;
  intervalGap: number;
  marginLabel: string;
  explanation: string;
}

export interface RangePlotMetrics {
  min: number;
  max: number;
  leaderLowPct: number;
  bandStartPct: number;
  bandWidthPct: number;
  isClearGap: boolean;
  rows: {
    entry: ModelEntry;
    lowPct: number;
    scorePct: number;
    highPct: number;
    isContender: boolean;
  }[];
}

export interface FilterState {
  role: RoleId;
  outcome: 'all' | OutcomeKind;
  labLens: LabId | null;
  query: string;
}

export interface BoardSummary {
  total: number;
  clearLeads: number;
  tooClose: number;
  oneLab: number;
  leadsByLab: Record<LabId, number>;
  contenderByLab: Record<LabId, number>;
  takeaway: string;
}

export function formatScore(score: number, unit: Unit): string {
  if (unit === 'ips') {
    return score.toFixed(3);
  }
  return Math.round(score).toLocaleString('en-US');
}

export function formatRange(low: number, high: number, unit: Unit): string {
  if (unit === 'ips') {
    return `${low.toFixed(3)}–${high.toFixed(3)}`;
  }
  return `${Math.round(low).toLocaleString('en-US')}–${Math.round(high).toLocaleString('en-US')}`;
}

export function formatMargin(delta: number, unit: Unit): string {
  if (unit === 'ips') {
    return `+${delta.toFixed(3)}`;
  }
  return delta < 1 ? '+<1 pt' : `+${Math.round(delta)} pts`;
}

/** A gap in words, for sentences. */
export function gapWords(delta: number, unit: Unit): string {
  if (unit === 'ips') return delta.toFixed(3);
  if (delta < 1) return 'less than 1 point';
  return `${Math.round(delta)} ${Math.round(delta) === 1 ? 'point' : 'points'}`;
}

export function evaluateTaskOutcome(task: TaskBenchmark): EvaluatedTask {
  const sortedEntries = [...task.entries].sort((a, b) => b.score - a.score);
  const leader = sortedEntries[0];
  const runnerUp = sortedEntries[1] ?? null;

  if (!runnerUp) {
    return {
      task,
      outcome: 'one-lab',
      sortedEntries,
      leader,
      runnerUp: null,
      nearest: null,
      contenders: [leader],
      scoreGap: 0,
      intervalGap: 0,
      marginLabel: 'Only lab ranked',
      explanation: `Only ${leader.lab} has a ranked entry on this board, so there is nothing to compare it with and it is not counted as a win.`,
    };
  }

  const contenders = sortedEntries.filter((entry) => entry.high >= leader.low);
  const scoreGap = Number((leader.score - runnerUp.score).toFixed(4));
  const nearest = sortedEntries.slice(1).reduce((a, b) => (b.high > a.high ? b : a));
  const intervalGap = Number((leader.low - nearest.high).toFixed(4));
  const isClearLead = contenders.length === 1;

  if (isClearLead) {
    return {
      task,
      outcome: 'clear-lead',
      sortedEntries,
      leader,
      runnerUp,
      nearest,
      contenders,
      scoreGap,
      intervalGap,
      marginLabel: formatMargin(scoreGap, task.unit),
      explanation: `${leader.lab}'s whole range sits above the others. ${nearest.lab}'s range stops ${gapWords(intervalGap, task.unit)} short of it.`,
    };
  }

  const otherLabs = contenders.slice(1).map((c) => c.lab);
  const joinedOthers =
    otherLabs.length === 1
      ? otherLabs[0]
      : `${otherLabs.slice(0, -1).join(', ')} and ${otherLabs[otherLabs.length - 1]}`;

  return {
    task,
    outcome: 'too-close',
    sortedEntries,
    leader,
    runnerUp,
    nearest,
    contenders,
    scoreGap,
    intervalGap,
    marginLabel: `${contenders.length}-way overlap`,
    explanation: `${joinedOthers}'s range${otherLabs.length > 1 ? 's reach' : ' reaches'} into ${leader.lab}'s. The scores are ${gapWords(scoreGap, task.unit)} apart, which is less than the uncertainty, so this board cannot separate them.`,
  };
}

export function computeRangeScale(evaluated: EvaluatedTask): RangePlotMetrics {
  const { sortedEntries, leader, nearest, outcome, contenders } = evaluated;
  const rawMin = Math.min(...sortedEntries.map((e) => e.low));
  const rawMax = Math.max(...sortedEntries.map((e) => e.high));
  const span = Math.max(rawMax - rawMin, evaluated.task.unit === 'ips' ? 0.01 : 20);
  const pad = span * 0.1;
  const min = rawMin - pad;
  const max = rawMax + pad;
  const totalSpan = max - min;

  const toPct = (val: number) => Math.max(0, Math.min(100, ((val - min) / totalSpan) * 100));

  const leaderLowPct = toPct(leader.low);
  let bandStartPct = leaderLowPct;
  let bandWidthPct = 0;

  if (nearest) {
    const runnerHighPct = toPct(nearest.high);
    if (outcome === 'clear-lead') {
      bandStartPct = runnerHighPct;
      bandWidthPct = Math.max(0, leaderLowPct - runnerHighPct);
    } else {
      bandStartPct = leaderLowPct;
      bandWidthPct = Math.max(0, Math.min(runnerHighPct, toPct(leader.high)) - leaderLowPct);
    }
  }

  const contenderLabs = new Set(contenders.map((c) => c.lab));

  return {
    min,
    max,
    leaderLowPct,
    bandStartPct,
    bandWidthPct,
    isClearGap: outcome === 'clear-lead',
    rows: sortedEntries.map((entry) => ({
      entry,
      lowPct: toPct(entry.low),
      scorePct: toPct(entry.score),
      highPct: toPct(entry.high),
      isContender: contenderLabs.has(entry.lab),
    })),
  };
}

export function filterTasks(tasks: EvaluatedTask[], filters: FilterState): EvaluatedTask[] {
  const normalizedQuery = filters.query.trim().toLowerCase();

  return tasks.filter((item) => {
    if (filters.role !== 'All' && !item.task.roles.includes(filters.role)) {
      return false;
    }

    if (filters.outcome !== 'all' && item.outcome !== filters.outcome) {
      return false;
    }

    if (filters.labLens) {
      const isTopTier = item.contenders.some((c) => c.lab === filters.labLens);
      if (!isTopTier) {
        return false;
      }
    }

    if (normalizedQuery) {
      const haystack = [
        item.task.title,
        item.task.category,
        item.task.summary,
        ...item.sortedEntries.map((e) => `${e.lab} ${e.model} ${e.setting ?? ''}`),
      ]
        .join(' ')
        .toLowerCase();
      if (!haystack.includes(normalizedQuery)) {
        return false;
      }
    }

    return true;
  });
}

export function computeBoardSummary(
  tasks: EvaluatedTask[],
  roleLabel: string | null,
  labLens: LabId | null
): BoardSummary {
  const leadsByLab: Record<LabId, number> = { Google: 0, Anthropic: 0, OpenAI: 0 };
  const contenderByLab: Record<LabId, number> = { Google: 0, Anthropic: 0, OpenAI: 0 };

  let clearLeads = 0;
  let tooClose = 0;
  let oneLab = 0;

  for (const item of tasks) {
    if (item.outcome === 'clear-lead') {
      clearLeads += 1;
      leadsByLab[item.leader.lab] += 1;
      contenderByLab[item.leader.lab] += 1;
    } else if (item.outcome === 'too-close') {
      tooClose += 1;
      for (const contender of item.contenders) {
        contenderByLab[contender.lab] += 1;
      }
    } else {
      oneLab += 1;
    }
  }

  const total = tasks.length;
  let takeaway = 'No tasks match the current filters.';

  if (total > 0) {
    if (labLens) {
      const leads = leadsByLab[labLens];
      const ties = contenderByLab[labLens] - leads;
      takeaway = `${labLens} holds a clear lead on ${leads} ${leads === 1 ? 'task' : 'tasks'} and shares the top tier on ${ties} more across the ${total} shown.`;
    } else {
      const rankedLabs = (['Anthropic', 'Google', 'OpenAI'] as LabId[]).sort((a, b) => {
        if (contenderByLab[b] !== contenderByLab[a]) {
          return contenderByLab[b] - contenderByLab[a];
        }
        return leadsByLab[b] - leadsByLab[a];
      });
      const bestLab = rankedLabs[0];
      const scopeLabel = roleLabel === null ? 'across all tracked tasks' : `for ${roleLabel.toLowerCase()} work`;
      takeaway = `${bestLab} covers the widest top tier ${scopeLabel}: ${leadsByLab[bestLab]} clear ${leadsByLab[bestLab] === 1 ? 'lead' : 'leads'} and ${contenderByLab[bestLab] - leadsByLab[bestLab]} ties (${contenderByLab[bestLab]} of ${total}).`;
    }
  }

  return {
    total,
    clearLeads,
    tooClose,
    oneLab,
    leadsByLab,
    contenderByLab,
    takeaway,
  };
}
