import { useEffect, useState } from 'react';
import { Code2, FlaskConical, ShieldAlert } from 'lucide-react';
import { apiFetch, fmtPct } from '../api';

interface Experiment {
  experiment_id: string;
  name: string;
  channel: string;
  design_type: string;
  design_type_normalized: 'randomized' | 'observational' | 'unsupported';
  hypothesis: string;
  primary_metric: string;
  start_date: string;
  end_date: string;
  status: string;
  control_label: string;
  treatment_label: string;
  control_n: number;
  control_conv: number;
  treatment_n: number;
  treatment_conv: number;
  statistics: {
    control_rate: number;
    control_ci_95: [number, number];
    treatment_rate: number;
    treatment_ci_95: [number, number];
    absolute_lift: number;
    relative_lift: number | null;
    lift_ci_95: [number, number];
    p_value: number;
    test_method: string;
    small_sample: boolean;
    planning_mde_abs: number;
    statistically_significant: boolean;
    recommended_min_n_per_arm: number;
    sample_size_adequate: boolean;
  };
  recommendation: string;
  verdict_code: 'scale' | 'iterate' | 'stop' | 'observational_locked' | 'design_locked' | 'in_progress';
  verdict_reason_code: string | null;
  causal_warning: string | null;
  rationale: string;
}

interface ExpResponse {
  summary: {
    total: number;
    scale_count: number;
    iterate_count: number;
    stop_count: number;
    observational_locked_count: number;
    in_progress_count: number;
    significant_underpowered_count: number;
  };
  methodology: { per_arm_ci: string; difference_ci: string; limitations: string[] };
  experiments: Experiment[];
}

export function ExperimentLabView({ onInspectSql }: { onInspectSql: (qid: string) => void }) {
  const [channel, setChannel] = useState('All');
  const [data, setData] = useState<ExpResponse | null>(null);

  useEffect(() => {
    const q = channel === 'All' ? '' : `?channel=${encodeURIComponent(channel)}`;
    apiFetch<ExpResponse>(`/api/experiments${q}`).then(setData);
  }, [channel]);

  if (!data) return <div className="p-8 text-sm text-slate-500">Loading growth experiments…</div>;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Growth Experimentation Lab</h1>
          <p className="text-xs text-slate-500">
            Deterministic two-proportion z-tests (Fisher exact for small samples), Wilson per-arm intervals, Newcombe intervals for the
            lift, a single 6 pp planning MDE, and fail-closed causal and running-test locks.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {['All', 'Email', 'LinkedIn', 'Event'].map((c) => (
            <button
              key={c}
              onClick={() => setChannel(c)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                channel === c ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
              }`}
            >
              {c}
            </button>
          ))}
          <button
            onClick={() => onInspectSql('08_experiment_channel_outcomes')}
            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700"
          >
            <Code2 className="h-3.5 w-3.5" /> SQL
          </button>
        </div>
      </div>

      {/* Verdict Summary Strip */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-5">
        <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-4">
          <div className="text-xs text-emerald-700">Scale (Significant &amp; Adequately Powered)</div>
          <div className="mt-1 text-2xl font-bold text-emerald-900">{data.summary.scale_count}</div>
        </div>
        <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4">
          <div className="text-xs text-amber-700">Iterate (incl. Significant but Underpowered)</div>
          <div className="mt-1 text-2xl font-bold text-amber-900">{data.summary.iterate_count}</div>
          <div className="text-[10px] text-amber-700">{data.summary.significant_underpowered_count} significant but underpowered</div>
        </div>
        <div className="rounded-xl border border-rose-200 bg-rose-50/50 p-4">
          <div className="text-xs text-rose-700">Stop (Negative Impact)</div>
          <div className="mt-1 text-2xl font-bold text-rose-900">{data.summary.stop_count}</div>
        </div>
        <div className="rounded-xl border border-slate-300 bg-slate-100 p-4">
          <div className="text-xs text-slate-700">Causal Lock (Observational / Unsupported)</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{data.summary.observational_locked_count}</div>
        </div>
        <div className="rounded-xl border border-sky-200 bg-sky-50/50 p-4">
          <div className="text-xs text-sky-700">Running (No Interim Verdict)</div>
          <div className="mt-1 text-2xl font-bold text-sky-900">{data.summary.in_progress_count}</div>
        </div>
      </div>
      <div className="rounded-lg border border-slate-200 bg-white p-3 text-[11px] text-slate-600">
        <strong>Interval types:</strong> {data.methodology.per_arm_ci} {data.methodology.difference_ci}{' '}
        <strong>Limitations:</strong> {data.methodology.limitations.join(' ')}
      </div>

      {/* Experiment Cards */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {data.experiments.map((e) => (
          <div key={e.experiment_id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="flex items-center gap-2">
                  <FlaskConical className="h-4 w-4 text-indigo-600" />
                  <span className="text-sm font-bold text-slate-900">{e.name}</span>
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">
                  {e.experiment_id} · {e.channel} · {e.start_date} to {e.end_date} · Metric: {e.primary_metric}
                </div>
              </div>
              <div className="flex items-center gap-1.5">
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                    e.design_type_normalized === 'randomized'
                      ? 'bg-indigo-100 text-indigo-800'
                      : 'bg-slate-200 text-slate-800'
                  }`}
                >
                  {e.design_type_normalized}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                    e.verdict_code === 'scale'
                      ? 'bg-emerald-100 text-emerald-800'
                      : e.verdict_code === 'stop'
                      ? 'bg-rose-100 text-rose-800'
                      : e.verdict_code === 'observational_locked' || e.verdict_code === 'design_locked'
                      ? 'bg-slate-800 text-white'
                      : e.verdict_code === 'in_progress'
                      ? 'bg-sky-100 text-sky-800'
                      : 'bg-amber-100 text-amber-800'
                  }`}
                >
                  {e.recommendation}
                </span>
              </div>
            </div>

            <p className="mt-2.5 text-xs text-slate-600">
              <strong>Hypothesis:</strong> {e.hypothesis}
            </p>

            {e.causal_warning && (
              <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-2.5 text-[11px] font-medium text-amber-900">
                <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{e.causal_warning}</span>
              </div>
            )}

            <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg bg-slate-50 p-3 text-xs">
              <div>
                <div className="text-[10px] text-slate-500">Control ({e.control_n})</div>
                <div className="font-bold text-slate-900">{fmtPct(e.statistics.control_rate)}</div>
                <div className="text-[10px] text-slate-500">
                  Rate 95% CI [{fmtPct(e.statistics.control_ci_95[0])}, {fmtPct(e.statistics.control_ci_95[1])}]
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Treatment ({e.treatment_n})</div>
                <div className="font-bold text-slate-900">{fmtPct(e.statistics.treatment_rate)}</div>
                <div className="text-[10px] text-slate-500">
                  Rate 95% CI [{fmtPct(e.statistics.treatment_ci_95[0])}, {fmtPct(e.statistics.treatment_ci_95[1])}]
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Absolute Lift (p={e.statistics.p_value})</div>
                <div
                  className={`font-bold ${
                    e.statistics.absolute_lift >= 0 ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  {e.statistics.absolute_lift >= 0 ? '+' : ''}
                  {(e.statistics.absolute_lift * 100).toFixed(1)} pp
                </div>
                <div className="text-[10px] text-slate-500">
                  Lift 95% CI [{(e.statistics.lift_ci_95[0] * 100).toFixed(1)}, {(e.statistics.lift_ci_95[1] * 100).toFixed(1)}] pp
                </div>
                <div className="text-[10px] text-slate-500">
                  Relative lift: {e.statistics.relative_lift == null ? 'undefined (control rate 0)' : fmtPct(e.statistics.relative_lift)}
                </div>
                <div className="text-[10px] text-slate-500">
                  Power ({(e.statistics.planning_mde_abs * 100).toFixed(0)} pp MDE):{' '}
                  {e.statistics.sample_size_adequate ? 'Adequate' : `Need ~${e.statistics.recommended_min_n_per_arm}/arm`}
                </div>
              </div>
            </div>

            <p className="mt-2.5 text-xs leading-relaxed text-slate-700">{e.rationale}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
