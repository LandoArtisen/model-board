import { ArrowUpRight } from 'lucide-react';
import { labMeta, type LabId } from '../data/models';
import type { EvaluatedTask } from '../utils/modelBoard';
import { IntervalPlot } from './IntervalPlot';

interface ModelCardProps {
  evaluated: EvaluatedTask;
  isSelected: boolean;
  labLens: LabId | null;
  onSelect: (id: string) => void;
}

export function ModelCard({
  evaluated,
  isSelected,
  labLens,
  onSelect,
}: ModelCardProps) {
  const { task, outcome, leader, contenders, marginLabel } = evaluated;

  const outcomeLabel =
    outcome === 'clear-lead'
      ? 'Clear lead'
      : outcome === 'too-close'
        ? 'Too close to call'
        : 'One lab only';

  const outcomeColor =
    outcome === 'clear-lead'
      ? 'text-emerald-700'
      : outcome === 'too-close'
        ? 'text-amber-700'
        : 'text-slate-500';

  const lensMatchesLeader = labLens && leader.lab === labLens && outcome === 'clear-lead';

  return (
    <article className="h-full">
      <button
        type="button"
        onClick={() => onSelect(task.id)}
        aria-pressed={isSelected}
        aria-label={`Inspect ${task.title}: ${outcomeLabel}`}
        className={`group flex h-full w-full flex-col justify-between rounded-xl border bg-white p-5 text-left transition-all duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-slate-900 ${
          isSelected
            ? 'border-slate-900 ring-1 ring-slate-900'
            : lensMatchesLeader
              ? 'border-slate-400 hover:border-slate-900'
              : 'border-slate-200 hover:border-slate-400'
        }`}
      >
        <div>
          <div className="flex items-center justify-between gap-2 text-xs">
            <div className="flex items-center gap-1.5 text-slate-500 min-w-0">
              <span className="truncate">{task.category}</span>
              <span aria-hidden="true">·</span>
              <span className={`font-semibold whitespace-nowrap ${outcomeColor}`}>
                {outcomeLabel}
              </span>
            </div>
            <span className="font-mono tabular-nums text-slate-500 whitespace-nowrap shrink-0">
              {marginLabel}
            </span>
          </div>

          <h3 className="mt-2 text-lg font-bold tracking-tight text-slate-900 group-hover:text-slate-950">
            {task.title}
          </h3>

          <div className="mt-2 min-h-[2.75rem] text-sm leading-snug text-slate-700">
            {outcome === 'clear-lead' ? (
              <p>
                <span className={`font-semibold ${labMeta(leader.lab).textClass}`}>
                  {leader.lab}
                </span>{' '}
                <span className="font-medium text-slate-900">
                  {leader.model}
                  {leader.setting ? ` (${leader.setting})` : ''}
                </span>
              </p>
            ) : (
              <p className="space-y-0.5">
                {contenders.map((entry, index) => (
                  <span key={entry.lab} className="inline">
                    {index > 0 && (
                      <span className="mx-1 text-slate-400">or</span>
                    )}
                    <span className={`font-semibold ${labMeta(entry.lab).textClass}`}>
                      {entry.lab}
                    </span>{' '}
                    <span className="text-slate-800">{entry.model}</span>
                  </span>
                ))}
                {task.alsoInRange.length > 0 && (
                  <span className="text-slate-500">
                    {' '}+ {task.alsoInRange.length} more within range
                  </span>
                )}
              </p>
            )}
          </div>

          <div className="mt-4 border-t border-slate-100 pt-4">
            <IntervalPlot evaluated={evaluated} compact />
          </div>
        </div>

        <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500">
          <span className="font-mono tabular-nums">
            Top 3 of {task.labsRanked} labs · {task.publishedDate}
            {task.stale ? ' · old data' : ''}
          </span>
          <span
            className={`inline-flex items-center gap-1 font-medium whitespace-nowrap transition-colors ${
              isSelected
                ? 'text-slate-900'
                : 'text-slate-600 group-hover:text-slate-900'
            }`}
          >
            {isSelected ? 'Viewing evidence' : 'Inspect'}
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
        </div>
      </button>
    </article>
  );
}
