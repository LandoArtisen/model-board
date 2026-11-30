import { labMeta as styleOf } from '../data/models';
import {
  computeRangeScale,
  formatScore,
  type EvaluatedTask,
} from '../utils/modelBoard';

interface IntervalPlotProps {
  evaluated: EvaluatedTask;
  compact?: boolean;
}

export function IntervalPlot({ evaluated, compact = false }: IntervalPlotProps) {
  const metrics = computeRangeScale(evaluated);

  return (
    <div
      className="w-full"
      role="img"
      aria-label={`Confidence intervals for ${evaluated.task.title}. ${evaluated.explanation}`}
    >
      <div className={compact ? 'space-y-2' : 'space-y-3'}>
        {metrics.rows.map((row) => {
          const labMeta = styleOf(row.entry.lab);
          const rangeWidth = Math.max(2, row.highPct - row.lowPct);

          return (
            <div
              key={row.entry.lab}
              className={`grid items-center gap-3 ${
                compact
                  ? 'grid-cols-[72px_1fr_52px] text-xs'
                  : 'grid-cols-[84px_1fr_62px] text-sm'
              }`}
            >
              <span
                title={row.entry.lab}
                className={`truncate font-medium ${
                  row.isContender ? labMeta.textClass : 'text-slate-500'
                }`}
              >
                {row.entry.lab}
              </span>

              <div
                className={`relative rounded-full bg-slate-100 ${
                  compact ? 'h-2' : 'h-3'
                }`}
              >
                {metrics.bandWidthPct > 0 && (
                  <div
                    className={`absolute inset-y-0 rounded-sm transition-all duration-200 ease-out ${
                      metrics.isClearGap ? 'bg-emerald-200/80' : 'bg-amber-200/85'
                    }`}
                    style={{
                      left: `${metrics.bandStartPct}%`,
                      width: `${metrics.bandWidthPct}%`,
                    }}
                  />
                )}

                <div
                  className="absolute inset-y-[-2px] border-l border-dashed border-slate-400 transition-all duration-200 ease-out"
                  style={{ left: `${metrics.leaderLowPct}%` }}
                />

                <div
                  className={`absolute top-1/2 -translate-y-1/2 rounded-full transition-all duration-200 ease-out ${
                    compact ? 'h-0.5' : 'h-1'
                  } ${row.isContender ? labMeta.barClass : 'bg-slate-400'}`}
                  style={{
                    left: `${row.lowPct}%`,
                    width: `${rangeWidth}%`,
                  }}
                />

                <div
                  className={`absolute top-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-white transition-all duration-200 ease-out ${
                    compact ? 'h-2.5 w-2.5' : 'h-3.5 w-3.5'
                  } ${row.isContender ? labMeta.barClass : 'bg-slate-400'}`}
                  style={{ left: `${row.scorePct}%` }}
                />
              </div>

              <span className="font-mono tabular-nums text-right text-slate-700 whitespace-nowrap">
                {formatScore(row.entry.score, evaluated.task.unit)}
              </span>
            </div>
          );
        })}
      </div>

      {!compact && (
        <p className="mt-3 text-xs text-slate-500">
          {metrics.isClearGap
            ? 'Shaded green band: gap no other range crosses. Dashed line: leader lower bound.'
            : 'Shaded amber band: interval overlap with the leader. Dashed line: leader lower bound.'}
        </p>
      )}
    </div>
  );
}
