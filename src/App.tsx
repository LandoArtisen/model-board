/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import { useEffect, useMemo, useRef, useState } from 'react';
import { RotateCcw, Search, X } from 'lucide-react';
import {
  labMeta,
  formatDay,
  loadBoard,
  type BoardData,
  type BoardStatus,
  type LabId,
  type RoleId,
} from './data/models';
import {
  computeBoardSummary,
  evaluateTaskOutcome,
  filterTasks,
  type OutcomeKind,
} from './utils/modelBoard';
import { track } from './analytics';
import { EvidencePanel } from './components/EvidencePanel';
import { ModelCard } from './components/ModelCard';

/** How many labs the Lab Lens shows. They are the ones with the widest top-tier coverage, whoever they are. */
const LENS_SIZE = 6;

/** Loads the live pipeline files, then draws the board. Nothing is shown from a built-in sample. */
export default function App() {
  const [loaded, setLoaded] = useState<{ board: BoardData; status: BoardStatus | null } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    loadBoard()
      .then((result) => { if (alive) setLoaded(result); })
      .catch((err: unknown) => { if (alive) setError(err instanceof Error ? err.message : String(err)); });
    return () => { alive = false; };
  }, []);

  if (loaded) return <Board board={loaded.board} status={loaded.status} />;

  return (
    <div className="flex min-h-screen items-center justify-center bg-[#f8f9fa] px-6 text-slate-900">
      <div className="max-w-md text-center" role="status" aria-live="polite">
        <p className="font-display text-lg font-bold tracking-tight">Model Board</p>
        {error ? (
          <>
            <p className="mt-2 text-sm text-slate-700">The board data could not be loaded ({error}).</p>
            <p className="mt-2 text-sm text-slate-600">
              Reload the page, or read the plain version at{' '}
              <a className="font-medium underline" href="/best.md">/best.md</a>.
            </p>
          </>
        ) : (
          <p className="mt-2 text-sm text-slate-600">Loading the latest results…</p>
        )}
      </div>
    </div>
  );
}

function Board({ board, status }: { board: BoardData; status: BoardStatus | null }) {
  const ROLES = board.roles;
  const TASK_BENCHMARKS = board.tasks;
  const evaluatedTasks = useMemo(
    () => TASK_BENCHMARKS.map(evaluateTaskOutcome),
    [TASK_BENCHMARKS]
  );

  const [role, setRole] = useState<RoleId>('All');
  const [outcome, setOutcome] = useState<'all' | OutcomeKind>('all');
  const [labLens, setLabLens] = useState<LabId | null>(null);
  const [query, setQuery] = useState('');
  const [selectedId, setSelectedId] = useState<string>(TASK_BENCHMARKS[0].id);
  const [showEvidence, setShowEvidence] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const activeRole = ROLES.find((r) => r.id === role);
  const roleLabel = role === 'All' || !activeRole ? null : activeRole.label;
  const checkedLine = status
    ? `Checked ${formatDay(status.checkedAt)}, ${status.checkedAt.slice(11, 16)} UTC`
    : `Updated ${board.updatedOn}`;

  const filteredTasks = useMemo(
    () => filterTasks(evaluatedTasks, { role, outcome, labLens, query }),
    [evaluatedTasks, role, outcome, labLens, query]
  );

  // The lens buttons are worked out with the lens itself switched off, so they do not reshuffle when one is picked.
  const lensSummary = useMemo(
    () => computeBoardSummary(filterTasks(evaluatedTasks, { role, outcome, labLens: null, query }), roleLabel, null),
    [evaluatedTasks, role, outcome, query, roleLabel]
  );
  const lensLabs = useMemo(() => {
    const labs = lensSummary.labsByCoverage.slice(0, LENS_SIZE);
    return labLens && !labs.includes(labLens) ? [...labs.slice(0, LENS_SIZE - 1), labLens] : labs;
  }, [lensSummary, labLens]);

  const summary = useMemo(
    () => computeBoardSummary(filteredTasks, roleLabel, labLens),
    [filteredTasks, roleLabel, labLens]
  );

  const activeTask = useMemo(() => {
    const inFiltered = filteredTasks.find((t) => t.task.id === selectedId);
    if (inFiltered) return inFiltered;
    return filteredTasks[0] ?? evaluatedTasks[0];
  }, [filteredTasks, evaluatedTasks, selectedId]);

  const hasActiveFilters =
    role !== 'All' || outcome !== 'all' || labLens !== null || query.trim() !== '';

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (
        event.key === '/' &&
        document.activeElement?.tagName !== 'INPUT' &&
        document.activeElement?.tagName !== 'TEXTAREA'
      ) {
        event.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const handleResetFilters = () => {
    setRole('All');
    setOutcome('all');
    setLabLens(null);
    setQuery('');
  };

  const handleSelectTask = (id: string) => {
    setSelectedId(id);
    setShowEvidence(true);
    track('inspect_task', { task: id });
    requestAnimationFrame(() => {
      document
        .getElementById('evidence')
        ?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    });
  };

  const handleToggleLabLens = (lab: LabId) => {
    setLabLens((prev) => (prev === lab ? null : lab));
    track('select_lab', { lab });
  };

  return (
    <div className="min-h-screen bg-[#f8f9fa] text-slate-900">
      {/* Top Bar: 3-zone contract */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-[#f8f9fa]/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-8 px-4 py-3.5 sm:px-6 lg:px-8">
          <a
            href="#top"
            className="font-display text-lg font-bold tracking-tight text-slate-950 whitespace-nowrap shrink-0"
          >
            Model Board
          </a>

          <nav
            aria-label="Primary"
            className="hidden items-center gap-6 text-sm font-medium text-slate-600 md:flex"
          >
            <a
              href="#model-grid"
              className="transition-colors hover:text-slate-950 whitespace-nowrap shrink-0"
            >
              Models
            </a>
            <a
              href="#evidence"
              onClick={() => setShowEvidence(true)}
              className="transition-colors hover:text-slate-950 whitespace-nowrap shrink-0"
            >
              Evidence
            </a>
            <a
              href="#lab-lens"
              className="transition-colors hover:text-slate-950 whitespace-nowrap shrink-0"
            >
              By Lab
            </a>
            <a
              href="#method"
              className="transition-colors hover:text-slate-950 whitespace-nowrap shrink-0"
            >
              Method
            </a>
          </nav>

          <button
            type="button"
            onClick={() => setShowEvidence((prev) => !prev)}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 whitespace-nowrap shrink-0"
          >
            {showEvidence ? 'Hide Evidence' : 'Show Evidence'}
          </button>
        </div>
      </header>

      <main id="top" className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
        {/* Editorial Hero + Board Tally */}
        <section className="grid grid-cols-1 gap-6 border-b border-slate-200 pb-6 lg:grid-cols-12 lg:items-end">
          <div className="lg:col-span-7">
            <p className="text-xs font-medium text-slate-500">
              Top 3 labs on every task · {board.labCount} labs in the running · {checkedLine} · Source boards {board.publishedRange}
            </p>
            <h1 className="mt-1.5 max-w-2xl text-3xl font-bold tracking-tight text-slate-950 sm:text-4xl">
              Which AI model leads for your work?
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-600 sm:text-base">
              The three best labs on each real task, whoever they are, each by
              its best model. A leader is named only when
              its entire confidence interval clears every other lab; overlapping
              scores stay marked too close to call.
            </p>
          </div>

          {/* Per-lab summary breakdown */}
          <div
            id="lab-lens"
            className="scroll-mt-20 rounded-xl border border-slate-200 bg-white p-4 sm:p-5 lg:col-span-5"
          >
            <div className="flex items-center justify-between gap-2 text-xs text-slate-500">
              <span className="truncate">
                Lab lens · the {lensLabs.length} labs most often top tier · click to filter
              </span>
              <span className="font-mono tabular-nums text-slate-700 whitespace-nowrap shrink-0">
                {summary.total} tasks
              </span>
            </div>

            <div className="mt-3 grid grid-cols-3 gap-2">
              {lensLabs.map((lab) => {
                const isActive = labLens === lab;
                const meta = labMeta(lab);
                const leads = lensSummary.leadsByLab[lab] ?? 0;
                return (
                  <button
                    key={lab}
                    type="button"
                    onClick={() => handleToggleLabLens(lab)}
                    aria-pressed={isActive}
                    className={`min-w-0 rounded-lg border px-2.5 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 sm:px-3 sm:py-2.5 ${
                      isActive
                        ? 'border-slate-900 bg-slate-900 text-white'
                        : 'border-slate-200 bg-slate-50/70 text-slate-900 hover:border-slate-400'
                    }`}
                  >
                    <div
                      className={`truncate text-xs font-semibold ${
                        isActive ? 'text-white' : meta.textClass
                      }`}
                    >
                      {lab}
                    </div>
                    <div
                      className={`mt-1 truncate font-mono text-xs font-semibold tabular-nums sm:text-sm ${
                        isActive ? 'text-white' : 'text-slate-900'
                      }`}
                    >
                      {leads} lead
                      {leads === 1 ? '' : 's'}
                    </div>
                    <div
                      className={`truncate font-mono text-[11px] tabular-nums sm:text-xs ${
                        isActive ? 'text-slate-300' : 'text-slate-500'
                      }`}
                    >
                      {lensSummary.contenderByLab[lab] ?? 0}/{lensSummary.total} top
                    </div>
                  </button>
                );
              })}
            </div>

            <p className="mt-3 text-xs leading-relaxed text-slate-600">
              {summary.takeaway}
            </p>
          </div>
        </section>

        {/* Filter & Search Controls */}
        <section
          aria-label="Filter models"
          className="mt-5 flex flex-col gap-3.5 border-b border-slate-200 pb-5"
        >
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            {/* Role Filter Buttons */}
            <div
              role="group"
              aria-label="Filter by work role"
              className="flex flex-wrap items-center gap-1.5"
            >
              {ROLES.map((item) => {
                const isSelected = role === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => { setRole(item.id); track('select_role', { role: item.label }); }}
                    aria-pressed={isSelected}
                    className={`rounded-lg px-3.5 py-2 text-xs font-medium transition-colors whitespace-nowrap shrink-0 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 ${
                      isSelected
                        ? 'bg-slate-900 text-white'
                        : 'border border-slate-200 bg-white text-slate-700 hover:border-slate-400 hover:text-slate-950'
                    }`}
                  >
                    {item.label}
                  </button>
                );
              })}
            </div>

            {/* Search Input */}
            <div className="relative w-full lg:w-72">
              <Search
                className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
                aria-hidden="true"
              />
              <label htmlFor="model-search" className="sr-only">
                Search tasks or models
              </label>
              <input
                ref={searchInputRef}
                id="model-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search tasks or models (/)"
                className="w-full rounded-lg border border-slate-200 bg-white py-2 pr-9 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => setQuery('')}
                  aria-label="Clear search query"
                  className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-1 text-slate-400 hover:text-slate-700"
                >
                  <X className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Outcome Segmented Control */}
            <div
              role="group"
              aria-label="Filter by outcome"
              className="inline-flex items-center gap-1 rounded-lg bg-slate-200/70 p-1"
            >
              {(
                [
                  { id: 'all', label: 'All results' },
                  { id: 'clear-lead', label: 'Clear leads' },
                  { id: 'too-close', label: 'Too close to call' },
                  { id: 'one-lab', label: 'One lab only' },
                ] as const
              ).map((opt) => {
                const isSelected = outcome === opt.id;
                return (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setOutcome(opt.id)}
                    aria-pressed={isSelected}
                    className={`rounded-md px-3 py-1.5 text-xs font-medium transition-colors whitespace-nowrap shrink-0 ${
                      isSelected
                        ? 'bg-white text-slate-950 shadow-xs'
                        : 'text-slate-600 hover:text-slate-950'
                    }`}
                  >
                    {opt.label}
                  </button>
                );
              })}
            </div>

            <div className="flex items-center gap-4 text-xs text-slate-600">
              <span className="font-mono tabular-nums">
                {summary.clearLeads} clear leads · {summary.tooClose} too close
                to call · {summary.oneLab} one lab only
              </span>
              {hasActiveFilters && (
                <button
                  type="button"
                  onClick={handleResetFilters}
                  className="inline-flex items-center gap-1 font-medium text-slate-900 underline decoration-slate-300 underline-offset-4 hover:decoration-slate-900 whitespace-nowrap shrink-0"
                >
                  <RotateCcw className="h-3 w-3" aria-hidden="true" />
                  Reset filters
                </button>
              )}
            </div>
          </div>
        </section>

        {/* Active Evidence Panel */}
        {showEvidence && filteredTasks.length > 0 && (
          <div className="mt-6">
            <EvidencePanel
              evaluated={activeTask}
              onClose={() => setShowEvidence(false)}
            />
          </div>
        )}

        {/* Responsive Grid Container for AI Model Information */}
        <section
          id="model-grid"
          aria-label="AI model task grid"
          className="mt-6 scroll-mt-20"
        >
          {activeRole?.note && roleLabel !== null && (
            <p className="mb-3 max-w-3xl text-sm text-slate-600">{activeRole.note}</p>
          )}
          <div className="mb-4 flex items-baseline justify-between gap-4">
            <h2 className="text-xl font-bold tracking-tight text-slate-950">
              {roleLabel === null ? 'All tracked tasks' : `${roleLabel} tasks`}
            </h2>
            <p className="text-xs font-mono tabular-nums text-slate-500">
              Showing {filteredTasks.length} of {evaluatedTasks.length}
            </p>
          </div>

          {filteredTasks.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white px-6 py-14 text-center">
              <h3 className="text-lg font-bold text-slate-900">
                No matching tasks found
              </h3>
              <p className="mt-1.5 text-sm text-slate-600">
                Try clearing your search query or switching back to all roles
                and outcomes.
              </p>
              <button
                type="button"
                onClick={handleResetFilters}
                className="mt-5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-slate-800 whitespace-nowrap"
              >
                Reset filters
              </button>
            </div>
          ) : (
            <div
              data-testid="model-grid"
              className="grid grid-cols-1 gap-5 md:grid-cols-2 xl:grid-cols-3"
            >
              {filteredTasks.map((evaluated) => (
                <ModelCard
                  key={evaluated.task.id}
                  evaluated={evaluated}
                  isSelected={showEvidence && activeTask.task.id === evaluated.task.id}
                  labLens={labLens}
                  onSelect={handleSelectTask}
                />
              ))}
            </div>
          )}
        </section>

        {/* Method & Limits Footer */}
        <footer
          id="method"
          className="mt-14 scroll-mt-20 grid grid-cols-1 gap-8 border-t border-slate-200 pt-8 text-sm text-slate-600 md:grid-cols-3"
        >
          <div>
            <h2 className="text-base font-bold text-slate-900">
              How results are decided
            </h2>
            <ul className="mt-2.5 space-y-1.5 leading-relaxed">
              <li>
                Every lab on a task&apos;s board is ranked by its best model.
                Each card shows the top three, whoever they are.
              </li>
              <li>
                <span className="font-medium text-emerald-700">Clear lead</span>{' '}
                means the leader&apos;s confidence interval sits completely
                above every other lab&apos;s range.
              </li>
              <li>
                <span className="font-medium text-amber-700">
                  Too close to call
                </span>{' '}
                means another lab&apos;s range overlaps the leader, so all
                overlapping labs are listed together.
              </li>
              <li>
                <span className="font-medium text-slate-700">One lab only</span>{' '}
                means the other two labs are not on that board, so it is not
                counted as a win.
              </li>
            </ul>
          </div>

          <div>
            <h2 className="text-base font-bold text-slate-900">
              Scope &amp; limits
            </h2>
            <ul className="mt-2.5 space-y-1.5 leading-relaxed">
              <li>
                Arena scores come from blind preference votes, not accuracy
                tests. Agent tasks use Arena&apos;s IPS score from real
                sessions, a small decimal on its own scale.
              </li>
              <li>
                Parenthetical labels such as (High), (xHigh), or (Max) indicate
                the reasoning effort tested on the board.
              </li>
              <li>
                A lab ranked fourth or lower can still be within the
                leader&apos;s range. The card says how many, and the evidence
                names them.
              </li>
              {board.unchecked.length > 0 && (
                <li>
                  Not checked this round ({board.unchecked.length}):{' '}
                  {board.unchecked.map((u) => u.title).join(', ')}. No result is
                  shown for a board that could not be read.
                </li>
              )}
              <li>
                Data:{' '}
                <a className="font-medium text-slate-900 underline decoration-slate-300 underline-offset-4" href={board.sourceUrl}>
                  {board.sourceName}
                </a>
                , {board.license}. Changes tracked since {board.trackingSince}.
              </li>
            </ul>
          </div>

          <div>
            <h2 className="text-base font-bold text-slate-900">
              For LLMs and scripts
            </h2>
            <ul className="mt-2.5 space-y-1.5 leading-relaxed">
              {[
                ['/best.json', 'every task, score, range and source'],
                ['/best.md', 'the same as Markdown tables'],
                ['/status.json', 'when the last 12-hour check ran'],
                ['/llms.txt', 'a short guide to all three'],
              ].map(([href, what]) => (
                <li key={href}>
                  <a className="font-mono text-slate-900 underline decoration-slate-300 underline-offset-4" href={href}>
                    {href}
                  </a>{' '}
                  {what}
                </li>
              ))}
            </ul>
          </div>
        </footer>
      </main>
    </div>
  );
}
