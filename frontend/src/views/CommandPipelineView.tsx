import { useEffect, useState } from 'react';
import { AlertTriangle, ArrowUpRight, Code2, TrendingUp } from 'lucide-react';
import { apiFetch, fmtPct, fmtUsd } from '../api';

interface DashboardData {
  kpis: {
    realized_revenue_usd: number;
    annual_target_revenue_usd: number;
    attainment_rate: number;
    qualified_pipeline_usd: number;
    weighted_pipeline_usd: number;
    q4_qualified_pipeline_usd: number;
    post_q4_qualified_pipeline_usd: number;
    q4_remaining_target_gap_usd: number;
    q4_coverage_vs_full_target_x: number | null;
    q4_coverage_vs_remaining_gap_x: number | null;
    win_rate: number | null;
    closed_deal_count: number;
    median_sales_cycle_days: number | null;
    avg_signed_to_live_days: number;
    launched_campaign_count: number;
    outstanding_campaign_count: number;
    outstanding_campaign_max_age_days: number | null;
    slowest_vertical: string | null;
    slowest_vertical_avg_signed_to_live_days: number | null;
    stalled_deal_count: number;
    stalled_pipeline_usd: number;
  };
  vertical_breakdown: {
    vertical: string;
    realized_revenue_usd: number;
    annual_target_revenue_usd: number;
    attainment_rate: number;
    qualified_pipeline_usd: number;
    q4_qualified_pipeline_usd: number;
    post_q4_qualified_pipeline_usd: number;
    q4_coverage_vs_full_target_x: number | null;
    q4_coverage_vs_remaining_gap_x: number | null;
    blended_roas: number;
  }[];
  funnel_stages: {
    stage_name: string;
    opps_reached: number;
    total_amount_usd: number;
    avg_dwell_days: number;
    step_conversion_rate: number;
    cumulative_conversion_rate: number;
  }[];
  monthly_forecast: {
    month_ym: string;
    quarter: string | null;
    within_target_period: boolean;
    target_revenue_usd: number | null;
    delivered_media_spend_usd: number;
    weighted_open_bookings_usd: number;
  }[];
  provenance: { engine_badge: string };
}

interface PipelineData {
  open_opportunities: {
    opp_id: string;
    account_name: string;
    vertical: string;
    stage: string;
    amount_usd: number;
    owner_rep: string;
    days_in_current_stage: number;
    is_stalled: boolean;
    recommended_next_action: string;
  }[];
  stalled_count: number;
  stalled_value_usd: number;
  expansion_candidates: {
    account_id: string;
    account_name: string;
    vertical: string;
    total_spend_usd: number;
    budget_realization_rate: number;
    closed_loop_roas: number;
    estimated_headroom_usd: number;
  }[];
  estimated_expansion_opportunity_usd: number;
  expansion_sizing_assumption: string;
}

const fmtX = (v: number | null | undefined) => (v == null ? '—' : `${v.toFixed(2)}x`);

const VERTICALS = ['All', 'DMO', 'Hotel & Resort', 'Airline', 'Cruise & Mobility', 'Travel Fintech'];

export function CommandPipelineView({ onInspectSql }: { onInspectSql: (qid: string) => void }) {
  const [vertical, setVertical] = useState('All');
  const [dash, setDash] = useState<DashboardData | null>(null);
  const [pipe, setPipe] = useState<PipelineData | null>(null);

  useEffect(() => {
    const q = vertical === 'All' ? '' : `?vertical=${encodeURIComponent(vertical)}`;
    Promise.all([
      apiFetch<DashboardData>(`/api/dashboard/overview${q}`),
      apiFetch<PipelineData>(`/api/pipeline/intelligence${q}`),
    ]).then(([d, p]) => {
      setDash(d);
      setPipe(p);
    });
  }, [vertical]);

  if (!dash || !pipe) {
    return <div className="p-8 text-sm text-slate-500">Loading commercial intelligence…</div>;
  }

  const maxFunnel = Math.max(1, ...dash.funnel_stages.map((s) => s.opps_reached));
  const maxMonth = Math.max(
    1,
    ...dash.monthly_forecast.map((m) => Math.max(m.target_revenue_usd ?? 0, m.delivered_media_spend_usd, m.weighted_open_bookings_usd)),
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Commercial Command & Pipeline Intelligence</h1>
          <p className="text-xs text-slate-500">
            Deterministic SQL analytics across Meridian Travel Media revenue targets, funnel conversion, stalled deals, and expansion pool.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={vertical}
            onChange={(e) => setVertical(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-xs"
          >
            {VERTICALS.map((v) => (
              <option key={v} value={v}>
                Vertical: {v}
              </option>
            ))}
          </select>
          <button
            onClick={() => onInspectSql('01_qualified_pipeline_coverage')}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
          >
            <Code2 className="h-3.5 w-3.5" />
            Inspect SQL
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-[11px] font-medium text-slate-500">Delivered Media Revenue (YTD)</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{fmtUsd(dash.kpis.realized_revenue_usd)}</div>
          <div className="mt-1 text-xs text-emerald-700">
            {fmtPct(dash.kpis.attainment_rate)} of {fmtUsd(dash.kpis.annual_target_revenue_usd)} target
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-[11px] font-medium text-slate-500">Qualified Open Pipeline</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{fmtUsd(dash.kpis.qualified_pipeline_usd)}</div>
          <div className="mt-1 text-xs text-slate-500">
            Q4-closing: {fmtUsd(dash.kpis.q4_qualified_pipeline_usd)} · after Q4: {fmtUsd(dash.kpis.post_q4_qualified_pipeline_usd)}
          </div>
          <div className="text-xs text-slate-500">
            Q4 coverage: {fmtX(dash.kpis.q4_coverage_vs_full_target_x)} of target · {fmtX(dash.kpis.q4_coverage_vs_remaining_gap_x)} of remaining gap
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-[11px] font-medium text-slate-500">Win Rate & Sales Cycle</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{fmtPct(dash.kpis.win_rate)}</div>
          <div className="mt-1 text-xs text-slate-500">
            {dash.kpis.closed_deal_count} closed deals · median won cycle: {dash.kpis.median_sales_cycle_days ?? '—'} days
          </div>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="text-[11px] font-medium text-slate-500">Avg Signed-to-Live (Launched Only)</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{dash.kpis.avg_signed_to_live_days}d</div>
          <div className="mt-1 text-xs text-amber-700">
            {dash.kpis.launched_campaign_count} launched · {dash.kpis.outstanding_campaign_count} outstanding
            {dash.kpis.outstanding_campaign_max_age_days != null ? ` (oldest ${dash.kpis.outstanding_campaign_max_age_days}d)` : ''}
          </div>
          {dash.kpis.slowest_vertical && vertical === 'All' && (
            <div className="text-xs text-slate-500">
              Slowest: {dash.kpis.slowest_vertical} {dash.kpis.slowest_vertical_avg_signed_to_live_days}d
            </div>
          )}
        </div>
        <div className="rounded-xl border border-rose-200 bg-rose-50/60 p-4 shadow-xs">
          <div className="text-[11px] font-medium text-rose-700">Stalled Deals (&gt;14d)</div>
          <div className="mt-1 text-2xl font-bold text-rose-900">{fmtUsd(dash.kpis.stalled_pipeline_usd)}</div>
          <div className="mt-1 text-xs text-rose-700">{dash.kpis.stalled_deal_count} opportunities at risk</div>
        </div>
      </div>

      {/* Funnel + Monthly Revenue vs Target */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Sales Funnel Stage Conversion</h2>
              <p className="text-xs text-slate-500">Derived from opportunity_stage_history (Query 02)</p>
            </div>
            <button onClick={() => onInspectSql('02_funnel_stage_conversion')} className="text-xs font-medium text-indigo-600 hover:underline">
              SQL →
            </button>
          </div>
          <div className="space-y-3">
            {dash.funnel_stages.map((s) => (
              <div key={s.stage_name}>
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-semibold text-slate-800">{s.stage_name}</span>
                  <span className="text-slate-600">
                    {s.opps_reached} opps · Step {fmtPct(s.step_conversion_rate, 0)} · Avg {s.avg_dwell_days}d
                  </span>
                </div>
                <div className="h-3 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-indigo-600 transition-all"
                    style={{ width: `${Math.round((s.opps_reached / maxFunnel) * 100)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Monthly Delivered Spend vs. Target · Weighted Open Bookings</h2>
              <p className="text-xs text-slate-500">
                Delivered spend (indigo) vs. target (dashed). Weighted open bookings by expected close month (emerald) are a separate
                bookings indicator, not recognized revenue, and are not added to delivered spend. Grey labels = no target set.
              </p>
            </div>
            <button onClick={() => onInspectSql('09_revenue_forecast_scenarios')} className="text-xs font-medium text-indigo-600 hover:underline">
              SQL →
            </button>
          </div>
          <div className="flex h-48 items-end gap-2 pt-4">
            {dash.monthly_forecast.map((m) => {
              const realH = Math.round((m.delivered_media_spend_usd / maxMonth) * 100);
              const pipeH = Math.round((m.weighted_open_bookings_usd / maxMonth) * 100);
              const tgtH = m.target_revenue_usd != null ? Math.round((m.target_revenue_usd / maxMonth) * 100) : null;
              return (
                <div key={m.month_ym} className="group relative flex flex-1 flex-col items-center">
                  <div className="relative flex h-36 w-full items-end justify-center gap-0.5">
                    <div className="flex h-full w-1/2 flex-col justify-end overflow-hidden rounded-t bg-slate-100">
                      <div style={{ height: `${realH}%` }} className="w-full bg-indigo-600" title={`Delivered spend: ${fmtUsd(m.delivered_media_spend_usd)}`} />
                    </div>
                    <div className="flex h-full w-1/2 flex-col justify-end overflow-hidden rounded-t bg-slate-50">
                      <div style={{ height: `${pipeH}%` }} className="w-full bg-emerald-400" title={`Weighted open bookings (not revenue): ${fmtUsd(m.weighted_open_bookings_usd)}`} />
                    </div>
                    {tgtH != null && (
                      <div
                        style={{ bottom: `${tgtH}%` }}
                        className="pointer-events-none absolute left-0 right-0 border-t-2 border-dashed border-amber-500"
                        title={`Target: ${fmtUsd(m.target_revenue_usd)}`}
                      />
                    )}
                  </div>
                  <span className={`mt-1.5 text-[10px] ${m.within_target_period ? 'text-slate-500' : 'text-slate-400 italic'}`}>
                    {m.month_ym.slice(2)}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Vertical Performance Table */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Commercial Performance by Travel Vertical</h2>
          <span className="text-[11px] text-slate-500">{dash.provenance.engine_badge}</span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 text-slate-600">
              <tr>
                <th className="px-3 py-2 font-semibold">Vertical</th>
                <th className="px-3 py-2 font-semibold">Delivered Revenue</th>
                <th className="px-3 py-2 font-semibold">Annual Target</th>
                <th className="px-3 py-2 font-semibold">Attainment</th>
                <th className="px-3 py-2 font-semibold">Qualified Pipeline (All)</th>
                <th className="px-3 py-2 font-semibold">Q4-Closing Pipeline</th>
                <th className="px-3 py-2 font-semibold">Q4 Coverage vs Target</th>
                <th className="px-3 py-2 font-semibold">Q4 Coverage vs Remaining Gap</th>
                <th className="px-3 py-2 font-semibold">Blended ROAS</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {dash.vertical_breakdown.map((v) => (
                <tr key={v.vertical} className="hover:bg-slate-50">
                  <td className="px-3 py-2.5 font-semibold text-slate-900">{v.vertical}</td>
                  <td className="px-3 py-2.5">{fmtUsd(v.realized_revenue_usd)}</td>
                  <td className="px-3 py-2.5 text-slate-600">{fmtUsd(v.annual_target_revenue_usd)}</td>
                  <td className="px-3 py-2.5 font-medium">{fmtPct(v.attainment_rate)}</td>
                  <td className="px-3 py-2.5">{fmtUsd(v.qualified_pipeline_usd)}</td>
                  <td className="px-3 py-2.5">{fmtUsd(v.q4_qualified_pipeline_usd)}</td>
                  <td className="px-3 py-2.5">{fmtX(v.q4_coverage_vs_full_target_x)}</td>
                  <td className="px-3 py-2.5">{fmtX(v.q4_coverage_vs_remaining_gap_x)}</td>
                  <td className="px-3 py-2.5 font-semibold text-emerald-700">{v.blended_roas}x</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Stalled Opportunities + Expansion Pool */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 text-rose-600" />
              <h2 className="text-sm font-semibold text-slate-900">Open Pipeline & Stalled Deal Risk</h2>
            </div>
            <button onClick={() => onInspectSql('03_stalled_opportunities_and_velocity')} className="text-xs font-medium text-indigo-600 hover:underline">
              SQL →
            </button>
          </div>
          <div className="space-y-2.5">
            {pipe.open_opportunities.slice(0, 8).map((o) => (
              <div
                key={o.opp_id}
                className={`rounded-lg border p-3 text-xs ${
                  o.is_stalled ? 'border-rose-200 bg-rose-50/40' : 'border-slate-200 bg-slate-50/50'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="font-semibold text-slate-900">
                    {o.account_name} <span className="font-normal text-slate-500">({o.vertical} · {o.owner_rep})</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900">{fmtUsd(o.amount_usd)}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        o.is_stalled ? 'bg-rose-100 text-rose-800' : 'bg-emerald-100 text-emerald-800'
                      }`}
                    >
                      {o.stage} · {o.days_in_current_stage}d
                    </span>
                  </div>
                </div>
                <p className="mt-1.5 text-[11px] text-slate-600">{o.recommended_next_action}</p>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-emerald-600" />
              <div>
                <h2 className="text-sm font-semibold text-slate-900">High-ROAS Expansion Pool</h2>
                <p className="text-[11px] text-slate-500">
                  Illustrative expansion sizing: <strong className="text-emerald-700">{fmtUsd(pipe.estimated_expansion_opportunity_usd)}</strong>
                </p>
                <p className="text-[10px] text-slate-400">{pipe.expansion_sizing_assumption}</p>
              </div>
            </div>
            <button onClick={() => onInspectSql('05_advertiser_spend_and_expansion')} className="text-xs font-medium text-indigo-600 hover:underline">
              SQL →
            </button>
          </div>
          <div className="space-y-2.5">
            {pipe.expansion_candidates.map((c) => (
              <div key={c.account_id} className="rounded-lg border border-emerald-200 bg-emerald-50/40 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900">{c.account_name}</span>
                  <span className="inline-flex items-center gap-0.5 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-bold text-emerald-800">
                    <ArrowUpRight className="h-3 w-3" /> {c.closed_loop_roas}x ROAS
                  </span>
                </div>
                <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-600">
                  <span>Spend: {fmtUsd(c.total_spend_usd)} ({fmtPct(c.budget_realization_rate, 0)} paced)</span>
                  <span>Headroom: {fmtUsd(c.estimated_headroom_usd)}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
