import type { LabId, ModelEntry, RoleId, TaskBenchmark, Unit } from '../data/models';

export type OutcomeKind = 'clear-lead' | 'too-close' | 'one-lab';

export interface EvaluatedTask {
  task: TaskBenchmark;
  outcome: OutcomeKind;
  sortedEntries: ModelEntry[];
  leader: ModelEntry;
  runnerUp: ModelEntry | null;
  /** The highest upper bound among every other lab on the board (not only the three shown). It decides how wide the gap is. */
  nearestHigh: number | null;
  /** Labs within the leader's range: the shown ones first, then any ranked fourth or lower. */
  contenderLabs: LabId[];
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
  /** Labs ordered by how many shown tasks they are top tier on, then by clear leads. */
  labsByCoverage: LabId[];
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

  if (!runnerUp || task.labsRanked <= 1) {
    return {
      task,
      outcome: 'one-lab',
      sortedEntries,
      leader,
      runnerUp: null,
      nearestHigh: null,
      contenderLabs: [leader.lab],
      contenders: [leader],
      scoreGap: 0,
      intervalGap: 0,
      marginLabel: 'Only lab ranked',
      explanation: `Only ${leader.lab} has a ranked entry on this board, so there is nothing to compare it with and it is not counted as a win.`,
    };
  }

  const contenders = sortedEntries.filter((entry) => entry.high >= leader.low);
  const scoreGap = Number((leader.score - runnerUp.score).toFixed(4));
  const shownHigh = Math.max(...sortedEntries.slice(1).map((entry) => entry.high));
  const nearestHigh = Math.max(shownHigh, task.nextHigh ?? shownHigh);
  const intervalGap = Number((leader.low - nearestHigh).toFixed(4));
  // A lab ranked fourth or lower can still reach the leader's range, so the three shown are not the whole story.
  const contenderLabs = [...contenders.map((c) => c.lab), ...task.alsoInRange.map((c) => c.lab)];
  const isClearLead = contenderLabs.length === 1;

  if (isClearLead) {
    return {
      task,
      outcome: 'clear-lead',
      sortedEntries,
      leader,
      runnerUp,
      nearestHigh,
      contenderLabs,
      contenders,
      scoreGap,
      intervalGap,
      marginLabel: formatMargin(scoreGap, task.unit),
      explanation: `${leader.lab}'s whole range sits above every other lab on this board. The nearest range stops ${gapWords(intervalGap, task.unit)} short of it.`,
    };
  }

  const otherLabs = contenderLabs.slice(1);
  const named = otherLabs.slice(0, 3);
  const rest = otherLabs.length - named.length;
  const joinedOthers =
    rest > 0
      ? `${named.join(', ')} and ${rest} more ${rest === 1 ? 'lab' : 'labs'}`
      : named.length === 1
        ? named[0]
        : `${named.slice(0, -1).join(', ')} and ${named[named.length - 1]}`;

  return {
    task,
    outcome: 'too-close',
    sortedEntries,
    leader,
    runnerUp,
    nearestHigh,
    contenderLabs,
    contenders,
    scoreGap,
    intervalGap,
    marginLabel: `${contenderLabs.length}-way overlap`,
    explanation: `${otherLabs.length > 1 ? `The ranges of ${joinedOthers} reach` : `${joinedOthers}'s range reaches`} into ${leader.lab}'s. The scores are ${gapWords(scoreGap, task.unit)} apart, which is less than the uncertainty, so this board cannot separate them.`,
  };
}

export function computeRangeScale(evaluated: EvaluatedTask): RangePlotMetrics {
  const { sortedEntries, leader, nearestHigh, outcome, contenders } = evaluated;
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

  if (nearestHigh !== null) {
    const runnerHighPct = toPct(nearestHigh);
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
      const isTopTier = item.contenderLabs.includes(filters.labLens);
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
  const leadsByLab: Record<LabId, number> = {};
  const contenderByLab: Record<LabId, number> = {};
  const bump = (rec: Record<LabId, number>, lab: LabId) => { rec[lab] = (rec[lab] ?? 0) + 1; };

  let clearLeads = 0;
  let tooClose = 0;
  let oneLab = 0;

  for (const item of tasks) {
    if (item.outcome === 'clear-lead') {
      clearLeads += 1;
      bump(leadsByLab, item.leader.lab);
      bump(contenderByLab, item.leader.lab);
    } else if (item.outcome === 'too-close') {
      tooClose += 1;
      for (const lab of new Set(item.contenderLabs)) {
        bump(contenderByLab, lab);
      }
    } else {
      oneLab += 1;
    }
  }

  const total = tasks.length;
  const labsByCoverage = Object.keys(contenderByLab).sort((a, b) => {
    if (contenderByLab[b] !== contenderByLab[a]) return contenderByLab[b] - contenderByLab[a];
    if ((leadsByLab[b] ?? 0) !== (leadsByLab[a] ?? 0)) return (leadsByLab[b] ?? 0) - (leadsByLab[a] ?? 0);
    return a.localeCompare(b);
  });
  let takeaway = 'No tasks match the current filters.';

  if (total > 0) {
    if (labLens) {
      const leads = leadsByLab[labLens] ?? 0;
      const ties = (contenderByLab[labLens] ?? 0) - leads;
      takeaway = `${labLens} holds a clear lead on ${leads} ${leads === 1 ? 'task' : 'tasks'} and shares the top tier on ${ties} more across the ${total} shown.`;
    } else if (labsByCoverage.length > 0) {
      const bestLab = labsByCoverage[0];
      const bestLeads = leadsByLab[bestLab] ?? 0;
      const scopeLabel = roleLabel === null ? 'across all tracked tasks' : `for ${roleLabel.toLowerCase()} work`;
      takeaway = `${bestLab} covers the widest top tier ${scopeLabel}: ${bestLeads} clear ${bestLeads === 1 ? 'lead' : 'leads'} and ${contenderByLab[bestLab] - bestLeads} ties (${contenderByLab[bestLab]} of ${total}).`;
    }
  }

  return {
    total,
    clearLeads,
    tooClose,
    oneLab,
    leadsByLab,
    contenderByLab,
    labsByCoverage,
    takeaway,
  };
}
