import { X } from 'lucide-react';
import { LAB_META } from '../data/models';
import {
  formatRange,
  formatScore,
  type EvaluatedTask,
} from '../utils/modelBoard';
import { IntervalPlot } from './IntervalPlot';

interface EvidencePanelProps {
  evaluated: EvaluatedTask;
  onClose?: () => void;
}

export function EvidencePanel({ evaluated, onClose }: EvidencePanelProps) {
  const { task, outcome, contenders, sortedEntries, explanation, marginLabel } =
    evaluated;

  const outcomeText =
    outcome === 'clear-lead'
      ? 'Clear lead'
      : outcome === 'too-close'
        ? 'Too close to call'
        : 'One lab only';

  const outcomeTextClass =
    outcome === 'clear-lead'
      ? 'text-emerald-700'
      : outcome === 'too-close'
        ? 'text-amber-700'
        : 'text-slate-600';

  return (
    <section
      id="evidence"
      aria-label={`Evidence for ${task.title}`}
      className="scroll-mt-20 rounded-xl border border-slate-200 bg-white p-6"
    >
      <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span>Selected evidence</span>
            <span aria-hidden="true">·</span>
            <span>{task.category}</span>
            <span aria-hidden="true">·</span>
            <span className={`font-semibold ${outcomeTextClass}`}>
              {outcomeText}
            </span>
            <span aria-hidden="true">·</span>
            <span className="font-mono tabular-nums text-slate-600">
              {marginLabel}
            </span>
          </div>
          <h2 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
            {task.title}
          </h2>
          <p className="mt-1 text-sm text-slate-600 max-w-2xl">
            {task.summary}
          </p>
        </div>

        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Collapse evidence panel"
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        )}
      </div>

      <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <div className="text-sm font-medium text-slate-900">
            {outcome === 'clear-lead' ? (
              <span>
                <span className={LAB_META[contenders[0].lab].textClass}>
                  {contenders[0].lab}
                </span>{' '}
                {contenders[0].model}
                {contenders[0].setting ? ` (${contenders[0].setting})` : ''}
              </span>
            ) : (
              <span>
                Top contenders:{' '}
                {contenders.map((entry, idx) => (
                  <span key={entry.lab}>
                    {idx > 0 && <span className="text-slate-400"> / </span>}
                    <span className={LAB_META[entry.lab].textClass}>
                      {entry.lab}
                    </span>{' '}
                    <span className="text-slate-800">{entry.model}</span>
                  </span>
                ))}
              </span>
            )}
          </div>
          <p className="mt-1.5 text-sm leading-relaxed text-slate-600">
            {explanation}
          </p>

          <div className="mt-5">
            <IntervalPlot evaluated={evaluated} />
          </div>
        </div>

        <div className="lg:col-span-7">
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-medium text-slate-500">
                  <th className="py-2 pr-4 font-medium whitespace-nowrap">
                    Lab
                  </th>
                  <th className="py-2 pr-4 font-medium whitespace-nowrap">
                    Model &amp; setting
                  </th>
                  <th className="py-2 px-3 text-right font-medium whitespace-nowrap">
                    Score
                  </th>
                  <th className="py-2 px-3 text-right font-medium whitespace-nowrap">
                    Range
                  </th>
                  <th className="py-2 pl-3 text-right font-medium whitespace-nowrap">
                    {task.unit === 'ips' ? 'Samples' : 'Votes'}
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {sortedEntries.map((entry) => {
                  const labMeta = LAB_META[entry.lab];
                  const isTop = contenders.some((c) => c.lab === entry.lab);

                  return (
                    <tr
                      key={entry.lab}
                      className={isTop ? 'bg-slate-50/70' : undefined}
                    >
                      <td
                        className={`py-2.5 pr-4 font-medium whitespace-nowrap ${labMeta.textClass}`}
                      >
                        {entry.lab}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-900 whitespace-nowrap">
                        {entry.model}
                        {entry.setting ? (
                          <span className="ml-1 text-slate-500">
                            ({entry.setting})
                          </span>
                        ) : null}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono font-medium tabular-nums text-slate-900 whitespace-nowrap">
                        {formatScore(entry.score, task.unit)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-600 whitespace-nowrap">
                        {formatRange(entry.low, entry.high, task.unit)}
                      </td>
                      <td className="py-2.5 pl-3 text-right font-mono tabular-nums text-slate-600 whitespace-nowrap">
                        {entry.votes === null ? 'n/a' : entry.votes.toLocaleString('en-US')}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <dl className="mt-5 grid grid-cols-1 gap-x-6 gap-y-3 border-t border-slate-200 pt-4 text-xs sm:grid-cols-3">
            <div>
              <dt className="text-slate-500">Source board</dt>
              <dd className="mt-0.5 font-mono text-slate-800">{task.board}</dd>
            </div>
            <div>
              <dt className="text-slate-500">Published</dt>
              <dd className="mt-0.5 font-mono tabular-nums text-slate-800">
                {task.publishedDate} · {task.modelsRanked} models ranked
                {task.stale ? ' · old data' : ''}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Metric scale</dt>
              <dd className="mt-0.5 text-slate-800">
                {task.unit === 'ips'
                  ? 'Agent Arena IPS score, from real sessions'
                  : 'Arena score, from blind preference votes'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Among all labs</dt>
              <dd className="mt-0.5 text-slate-800">
                {task.allLabsPosition === 1
                  ? 'Also first on the full board'
                  : task.allLabsPosition
                    ? `Number ${task.allLabsPosition}. Board leader: ${task.allLabsTop ?? 'unknown'}`
                    : 'Unknown'}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Result changed</dt>
              <dd className="mt-0.5 text-slate-800">
                {task.changedOn ?? 'No change recorded yet'}
              </dd>
            </div>
          </dl>
        </div>
      </div>
    </section>
  );
}
