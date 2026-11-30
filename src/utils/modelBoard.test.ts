// Run with: npm test   (reads the real docs/best.json; there is no sample data)
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { adaptBoard, splitModel, type RawBoard, type TaskBenchmark } from '../data/models.ts';
import {
  computeBoardSummary,
  computeRangeScale,
  evaluateTaskOutcome,
  filterTasks,
  formatMargin,
  formatScore,
} from './modelBoard.ts';

const raw = JSON.parse(fs.readFileSync(new URL('../../docs/best.json', import.meta.url), 'utf8')) as RawBoard & {
  summary: { clear_leads: Record<string, number>; ties: number; only_entry: number; unchecked: number; tasks: number };
  labs: Record<string, { name: string; top3: number }>;
};
const board = adaptBoard(raw);
const evaluated = board.tasks.map(evaluateTaskOutcome);
const VERDICT = { 'clear-lead': 'clear', 'too-close': 'tie', 'one-lab': 'only_entry' } as const;

const entry = (lab: string, score: number, low: number, high: number) => ({ lab, model: lab + ' model', score, low, high, votes: 1000 });
const fake = (entries: ReturnType<typeof entry>[], extra: Partial<TaskBenchmark> = {}): TaskBenchmark => ({
  id: 'fake', title: 'Fake', category: 'Test', roles: ['engineer'], summary: '', board: 'Arena · x / y', publishedDate: '1 Jan 2026',
  unit: 'elo', modelsRanked: 10, entries, stale: false, labsRanked: entries.length, alsoInRange: [], nextHigh: null, pipelineVerdict: 'clear', changedOn: null,
  ...extra,
});

test('every live task is adapted, or listed as not checked', () => {
  assert.equal(board.tasks.length + board.unchecked.length, raw.tasks.length);
  assert.ok(board.tasks.length >= 30, `only ${board.tasks.length} tasks adapted`);
  assert.equal(board.unchecked.length, raw.summary.unchecked);
});

test('the page reaches the same verdict as the pipeline on every live task', () => {
  const mismatches = evaluated.filter((e) => VERDICT[e.outcome] !== e.task.pipelineVerdict).map((e) => e.task.id);
  assert.deepEqual(mismatches, []);
});

test('CONTROL: a flipped pipeline verdict is caught by the same comparison', () => {
  const flipped = evaluated.map((e, i) => (i === 0 ? { ...e, task: { ...e.task, pipelineVerdict: e.task.pipelineVerdict === 'tie' ? 'clear' as const : 'tie' as const } } : e));
  const mismatches = flipped.filter((e) => VERDICT[e.outcome] !== e.task.pipelineVerdict);
  assert.equal(mismatches.length, 1);
});

test('summary counts equal the pipeline summary, for every lab that leads', () => {
  const s = computeBoardSummary(evaluated, null, null);
  assert.equal(s.total, raw.summary.tasks - raw.summary.unchecked);
  assert.equal(s.tooClose, raw.summary.ties);
  assert.equal(s.oneLab, raw.summary.only_entry);
  const expected = Object.fromEntries(Object.entries(raw.summary.clear_leads).map(([id, n]) => [raw.labs[id].name, n]));
  assert.deepEqual(s.leadsByLab, expected);
});

test('the board is not limited to a fixed three labs', () => {
  const shown = new Set(board.tasks.flatMap((t) => t.entries.map((e) => e.lab)));
  assert.ok(shown.size > 3, `only ${[...shown].join(', ')} appear`);
  assert.ok(board.tasks.every((t) => t.entries.length === Math.min(3, t.labsRanked)), 'a card must show the top three labs');
  assert.ok(board.tasks.every((t) => new Set(t.entries.map((e) => e.lab)).size === t.entries.length), 'a lab appears once per card');
  for (const t of board.tasks) {
    const scores = t.entries.map((e) => e.score);
    assert.deepEqual(scores, [...scores].sort((a, b) => b - a), `${t.id} is not in score order`);
  }
});

test('non-overlapping ranges are a clear lead; the gap is measured to the range that reaches highest', () => {
  // Meta is third on score but its range reaches higher than Anthropic's.
  const r = evaluateTaskOutcome(fake([entry('Google', 1500, 1490, 1510), entry('Anthropic', 1470, 1466, 1474), entry('Meta', 1465, 1445, 1485)]));
  assert.equal(r.outcome, 'clear-lead');
  assert.equal(r.leader.lab, 'Google');
  assert.equal(r.nearestHigh, 1485);
  assert.equal(r.intervalGap, 5);
  assert.equal(r.marginLabel, '+30 pts');
});

test('a lab outside the top three that reaches the leader makes it too close, and narrows the gap', () => {
  const shown = [entry('Google', 1500, 1490, 1510), entry('Anthropic', 1470, 1466, 1474), entry('Meta', 1465, 1445, 1480)];
  const tied = evaluateTaskOutcome(fake(shown, { labsRanked: 9, nextHigh: 1495, alsoInRange: [{ lab: 'Wide Lab', model: 'w', rank: 7 }] }));
  assert.equal(tied.outcome, 'too-close');
  assert.deepEqual(tied.contenderLabs, ['Google', 'Wide Lab']);
  assert.equal(tied.marginLabel, '2-way overlap');
  const clear = evaluateTaskOutcome(fake(shown, { labsRanked: 9, nextHigh: 1488 }));
  assert.equal(clear.outcome, 'clear-lead');
  assert.equal(clear.intervalGap, 2);
});

test('overlapping ranges are too close, with every overlapping lab listed', () => {
  const r = evaluateTaskOutcome(fake([entry('Google', 1500, 1490, 1510), entry('Anthropic', 1495, 1485, 1505), entry('OpenAI', 1400, 1390, 1410)]));
  assert.equal(r.outcome, 'too-close');
  assert.deepEqual(r.contenders.map((c) => c.lab), ['Google', 'Anthropic']);
  assert.equal(r.marginLabel, '2-way overlap');
});

test('a single lab is one-lab, never a lead', () => {
  assert.equal(evaluateTaskOutcome(fake([entry('Google', 1500, 1490, 1510)])).outcome, 'one-lab');
});

test('units: Arena scores are whole numbers, agent IPS scores keep three decimals', () => {
  assert.equal(formatScore(1526.54, 'elo'), '1,527');
  assert.equal(formatScore(0.2713, 'ips'), '0.271');
  assert.equal(formatMargin(0.012, 'ips'), '+0.012');
  const agents = board.tasks.find((t) => t.id === 'agents');
  if (agents) assert.equal(agents.unit, 'ips');
});

test('model names: a thinking setting is split off, other brackets stay', () => {
  assert.deepEqual(splitModel('Gemini 4 Carbon (High)'), { model: 'Gemini 4 Carbon', setting: 'High' });
  assert.deepEqual(splitModel('GPT-5.2 Chat (20260210)'), { model: 'GPT-5.2 Chat (20260210)' });
});

test('filters: role, outcome, lab lens and search each narrow the live board', () => {
  const all = { role: 'All', outcome: 'all' as const, labLens: null, query: '' };
  assert.equal(filterTasks(evaluated, all).length, evaluated.length);
  const role = board.roles[1];
  const audience = raw.audiences!.find((a) => a.id === role.id)!;
  assert.deepEqual(filterTasks(evaluated, { ...all, role: role.id }).map((e) => e.task.id).sort(), audience.tasks.filter((id) => board.tasks.some((t) => t.id === id)).sort());
  assert.equal(filterTasks(evaluated, { ...all, outcome: 'too-close' }).length, raw.summary.ties);
  const lens = computeBoardSummary(evaluated, null, null).labsByCoverage[0];
  const lensed = filterTasks(evaluated, { ...all, labLens: lens });
  assert.ok(lensed.length > 0 && lensed.every((e) => e.contenderLabs.includes(lens)));
  const first = evaluated[0];
  assert.ok(filterTasks(evaluated, { ...all, query: first.leader.model.toLowerCase() }).some((e) => e.task.id === first.task.id));
  assert.equal(filterTasks(evaluated, { ...all, query: 'nonexistent-xyz' }).length, 0);
});

test('every plotted percentage on every live task is ordered and inside 0 to 100', () => {
  for (const item of evaluated) {
    const scale = computeRangeScale(item);
    assert.ok(scale.bandStartPct >= 0 && scale.bandStartPct + scale.bandWidthPct <= 100.001, item.task.id);
    for (const row of scale.rows) {
      assert.ok(row.lowPct >= 0 && row.lowPct <= row.scorePct && row.scorePct <= row.highPct && row.highPct <= 100, item.task.id);
    }
  }
});
