import { useEffect, useState } from 'react';
import { Calculator, CheckSquare, Code2, Rocket, ShieldAlert } from 'lucide-react';
import { apiFetch, fmtPct, fmtUsd } from '../api';

interface Segment {
  segment_id: string;
  segment_name: string;
  travel_vertical: string;
  origin_region: string;
  intent_window: string;
  realized_ecpm: number;
  realized_ctr: number;
  realized_cvr: number;
  realized_roas: number;
  benchmark_basis: 'realized_delivery' | 'assumed_defaults';
  roas_basis_note: string;
  avg_booking_value_usd: number;
  trailing_3m_searches: number;
}

interface Placement {
  key: string;
  label: string;
  cpm_mult: number;
  ctr_mult: number;
  cvr_mult: number;
}

interface SimScenario {
  scenario: string;
  effective_cpm_usd: number;
  estimated_impressions: number;
  inventory_capped: boolean;
  requested_budget_usd: number;
  effective_spend_usd: number;
  unspendable_budget_usd: number;
  estimated_clicks: number;
  estimated_conversions: number;
  estimated_booking_value_usd: number;
  estimated_cpa_usd: number | null;
  estimated_roas: number;
}

interface SimResult {
  segment_name: string;
  placement_label: string;
  scenarios: { conservative: SimScenario; base: SimScenario; upside: SimScenario };
  formulas: Record<string, string>;
  assumptions: string[];
  saturation_warning: string | null;
  disclaimer: string;
  advertiser_brief: { headline: string; executive_narrative: string; provenance: { badge: string } };
}

interface LaunchAsset {
  asset_id: string;
  asset_type: string;
  status: 'Approved' | 'Pending QA' | 'Missing';
  due_date: string;
  blocker_reason: string;
}

interface LaunchCampaign {
  campaign_id: string;
  campaign_name: string;
  account_name: string;
  vertical: string;
  booked_budget_usd: number;
  signed_date: string;
  target_launch_date: string;
  owner_ad_ops: string;
  computed_status: string;
  assets_approved: number;
  assets_total: number;
  readiness_pct: number;
  assets: LaunchAsset[];
}

interface LaunchData {
  prelaunch_campaigns: LaunchCampaign[];
  bottlenecks_by_vertical: {
    vertical: string;
    avg_signed_to_live_days: number;
    on_time_launch_rate: number;
    creative_spec_issues: number;
    tracking_pixel_issues: number;
    prelaunch_budget_at_risk_usd: number;
  }[];
}

export function CampaignMediaView({ onInspectSql }: { onInspectSql: (qid: string) => void }) {
  const [tab, setTab] = useState<'planner' | 'launch'>('planner');
  const [segments, setSegments] = useState<Segment[]>([]);
  const [placements, setPlacements] = useState<Placement[]>([]);
  const [segmentId, setSegmentId] = useState('SEG-01');
  const [budget, setBudget] = useState(75000);
  const [weeks, setWeeks] = useState(8);
  const [placement, setPlacement] = useState<'app_native_search' | 'partner_booking_confirm' | 'destination_takeover'>('app_native_search');
  const [advertiserName, setAdvertiserName] = useState('Visit Cascadia Tourism');
  const [sim, setSim] = useState<SimResult | null>(null);

  const [launches, setLaunches] = useState<LaunchData | null>(null);
  const [blockerSummaries, setBlockerSummaries] = useState<Record<string, { summary: string; handoff_nudge_draft: string }>>({});

  useEffect(() => {
    apiFetch<{ segments: Segment[]; placements: Placement[] }>('/api/media/segments').then((d) => {
      setSegments(d.segments);
      setPlacements(d.placements);
    });
    loadLaunches();
  }, []);

  const loadLaunches = () => {
    apiFetch<LaunchData>('/api/campaigns/launches').then(setLaunches);
  };

  useEffect(() => {
    if (!segmentId) return;
    apiFetch<SimResult>('/api/media/simulate', {
      method: 'POST',
      body: JSON.stringify({
        segment_id: segmentId,
        budget_usd: budget,
        flight_weeks: weeks,
        placement_mix: placement,
        advertiser_name: advertiserName,
      }),
    }).then(setSim);
  }, [segmentId, budget, weeks, placement, advertiserName]);

  const toggleAsset = async (campaignId: string, asset: LaunchAsset) => {
    const nextStatus = asset.status === 'Approved' ? 'Missing' : 'Approved';
    await apiFetch(`/api/campaigns/${campaignId}/assets/${asset.asset_id}`, {
      method: 'PATCH',
      body: JSON.stringify({ status: nextStatus }),
    });
    loadLaunches();
  };

  const fetchBlockerSummary = async (campaignId: string) => {
    const res = await apiFetch<{ summary: string; handoff_nudge_draft: string }>(`/api/campaigns/${campaignId}/blocker-summary`, {
      method: 'POST',
    });
    setBlockerSummaries((prev) => ({ ...prev, [campaignId]: res }));
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Campaign Activation & Media Planner</h1>
          <p className="text-xs text-slate-500">
            Pre-sale transparent media scenario planning paired directly with post-sale signed-to-live Ad Ops activation readiness.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setTab('planner')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
              tab === 'planner' ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <Calculator className="h-3.5 w-3.5" /> Media Planning Simulator
          </button>
          <button
            onClick={() => setTab('launch')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
              tab === 'launch' ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <Rocket className="h-3.5 w-3.5" /> Signed-to-Live Workspace
          </button>
        </div>
      </div>

      {tab === 'planner' && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-900">Scenario Configuration</h2>
              <button onClick={() => onInspectSql('07_campaign_performance_benchmarks')} className="text-xs text-indigo-600 hover:underline">
                Benchmarks SQL
              </button>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Advertiser Name (For Brief Preview)</label>
              <input
                value={advertiserName}
                onChange={(e) => setAdvertiserName(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">First-Party Audience Segment</label>
              <select
                value={segmentId}
                onChange={(e) => setSegmentId(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              >
                {segments.map((s) => (
                  <option key={s.segment_id} value={s.segment_id}>
                    {s.segment_id} · {s.segment_name} (${s.realized_ecpm} CPM
                    {s.benchmark_basis === 'assumed_defaults' ? ', assumed benchmarks — no delivery history' : ''})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-slate-600">Placement Mix</label>
              <select
                value={placement}
                onChange={(e) => setPlacement(e.target.value as typeof placement)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs"
              >
                {placements.map((p) => (
                  <option key={p.key} value={p.key}>
                    {p.label} (CPM ×{p.cpm_mult})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs">
                <span className="font-medium text-slate-600">Campaign Budget</span>
                <span className="font-bold text-slate-900">{fmtUsd(budget)}</span>
              </div>
              <input
                type="range"
                min={10000}
                max={400000}
                step={5000}
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                className="w-full accent-indigo-600"
              />
            </div>

            <div>
              <div className="mb-1 flex justify-between text-xs">
                <span className="font-medium text-slate-600">Flight Duration</span>
                <span className="font-bold text-slate-900">{weeks} weeks</span>
              </div>
              <input
                type="range"
                min={2}
                max={26}
                step={1}
                value={weeks}
                onChange={(e) => setWeeks(Number(e.target.value))}
                className="w-full accent-indigo-600"
              />
            </div>
          </div>

          <div className="space-y-4 lg:col-span-8">
            {sim && (
              <>
                <div className="rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
                  <strong>Scenario Forecast Disclaimer:</strong> {sim.disclaimer}
                </div>

                {sim.saturation_warning && (
                  <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                    <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>{sim.saturation_warning}</span>
                  </div>
                )}

                <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                  {([sim.scenarios.conservative, sim.scenarios.base, sim.scenarios.upside] as SimScenario[]).map((sc, i) => (
                    <div
                      key={sc.scenario}
                      className={`rounded-xl border p-4 shadow-xs ${
                        i === 1 ? 'border-indigo-300 bg-indigo-50/40' : 'border-slate-200 bg-white'
                      }`}
                    >
                      <div className="text-xs font-bold text-slate-900">{sc.scenario}</div>
                      <div className="mt-3 space-y-1.5 text-xs">
                        <div className="flex justify-between">
                          <span className="text-slate-500">Requested Budget</span>
                          <span className="font-semibold">{fmtUsd(sc.requested_budget_usd)}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Deliverable Spend</span>
                          <span className="font-semibold">{fmtUsd(sc.effective_spend_usd)}</span>
                        </div>
                        {sc.unspendable_budget_usd > 0 && (
                          <div className="flex justify-between text-rose-700">
                            <span>Unspendable (Inventory Cap)</span>
                            <span className="font-semibold">{fmtUsd(sc.unspendable_budget_usd)}</span>
                          </div>
                        )}
                        <div className="flex justify-between">
                          <span className="text-slate-500">Est. Impressions</span>
                          <span className="font-semibold">{sc.estimated_impressions.toLocaleString()}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Est. Clicks</span>
                          <span className="font-semibold">{sc.estimated_clicks.toLocaleString()}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Est. Bookings</span>
                          <span className="font-semibold">{sc.estimated_conversions.toLocaleString()}</span>
                        </div>
                        <div className="flex justify-between">
                          <span className="text-slate-500">Effective CPM</span>
                          <span className="font-semibold">${sc.effective_cpm_usd.toFixed(2)}</span>
                        </div>
                        <div className="flex justify-between border-t border-slate-200 pt-1.5">
                          <span className="font-semibold text-slate-700">Scenario ROAS (on deliverable spend)</span>
                          <span className="font-bold text-emerald-700">{sc.estimated_roas}x</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>

                {/* Advertiser-Facing Media Plan Brief Preview */}
                <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900">{sim.advertiser_brief.headline}</h3>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
                      {sim.advertiser_brief.provenance.badge}
                    </span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-700">{sim.advertiser_brief.executive_narrative}</p>

                  <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="mb-1 text-[11px] font-semibold uppercase text-slate-500">Transparent Formulas</div>
                      <ul className="space-y-1 font-mono text-[11px] text-slate-700">
                        {Object.entries(sim.formulas).map(([k, v]) => (
                          <li key={k}>
                            <strong>{k}</strong> = {v}
                          </li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-lg bg-slate-50 p-3">
                      <div className="mb-1 text-[11px] font-semibold uppercase text-slate-500">Forecast Assumptions</div>
                      <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-600">
                        {sim.assumptions.map((a, idx) => (
                          <li key={idx}>{a}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {tab === 'launch' && launches && (
        <div className="space-y-5">
          {/* Bottleneck Summary by Vertical */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Signed-to-Live Bottlenecks by Vertical</h2>
                <p className="text-xs text-slate-500">Hotel & Resort averages 18.3 days due to mobile native creative specs & checkout pixel delays.</p>
              </div>
              <button
                onClick={() => onInspectSql('04_signed_to_live_bottlenecks')}
                className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline"
              >
                <Code2 className="h-3.5 w-3.5" /> Inspect SQL
              </button>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-3 py-2 font-semibold">Vertical</th>
                    <th className="px-3 py-2 font-semibold">Avg Signed-to-Live (Launched Only)</th>
                    <th className="px-3 py-2 font-semibold">On-Time Launch Rate</th>
                    <th className="px-3 py-2 font-semibold">Creative Spec Issues</th>
                    <th className="px-3 py-2 font-semibold">Tracking Pixel Issues</th>
                    <th className="px-3 py-2 font-semibold">Pre-Launch Budget at Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {launches.bottlenecks_by_vertical.map((b) => (
                    <tr key={b.vertical}>
                      <td className="px-3 py-2 font-semibold text-slate-900">{b.vertical}</td>
                      <td className={`px-3 py-2 font-bold ${b.avg_signed_to_live_days > 14 ? 'text-rose-700' : 'text-emerald-700'}`}>
                        {b.avg_signed_to_live_days} days
                      </td>
                      <td className="px-3 py-2">{fmtPct(b.on_time_launch_rate, 0)}</td>
                      <td className="px-3 py-2">{b.creative_spec_issues}</td>
                      <td className="px-3 py-2">{b.tracking_pixel_issues}</td>
                      <td className="px-3 py-2 font-medium">{fmtUsd(b.prelaunch_budget_at_risk_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Interactive Pre-Launch Readiness Cards */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {launches.prelaunch_campaigns.map((c) => (
              <div key={c.campaign_id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-slate-900">{c.campaign_name}</div>
                    <div className="text-[11px] text-slate-500">
                      {c.vertical} · IO {fmtUsd(c.booked_budget_usd)} · Target Launch: {c.target_launch_date} · Ad Ops: {c.owner_ad_ops}
                    </div>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                      c.computed_status === 'Ready to Traffic'
                        ? 'bg-emerald-100 text-emerald-800'
                        : 'bg-rose-100 text-rose-800'
                    }`}
                  >
                    {c.computed_status} ({c.readiness_pct}%)
                  </span>
                </div>

                <div className="mt-3 space-y-1.5">
                  {c.assets.map((a) => (
                    <div key={a.asset_id} className="flex items-center justify-between rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs">
                      <button
                        onClick={() => toggleAsset(c.campaign_id, a)}
                        className="flex items-center gap-2 text-left"
                        title="Click to toggle readiness in your demo session"
                      >
                        <CheckSquare className={`h-4 w-4 ${a.status === 'Approved' ? 'text-emerald-600' : 'text-slate-400'}`} />
                        <div>
                          <span className="font-medium text-slate-800">{a.asset_type}</span>
                          {a.blocker_reason && a.status !== 'Approved' && (
                            <p className="text-[10px] text-rose-700">{a.blocker_reason}</p>
                          )}
                        </div>
                      </button>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                          a.status === 'Approved'
                            ? 'bg-emerald-100 text-emerald-800'
                            : a.status === 'Pending QA'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {a.status}
                      </span>
                    </div>
                  ))}
                </div>

                <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5">
                  <span className="text-[11px] text-slate-500">Click any requirement above to test readiness recalculation</span>
                  <button
                    onClick={() => fetchBlockerSummary(c.campaign_id)}
                    className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                  >
                    Generate Handoff Nudge
                  </button>
                </div>

                {blockerSummaries[c.campaign_id] && (
                  <div className="mt-2.5 rounded-lg border border-indigo-200 bg-indigo-50/50 p-2.5 text-[11px] text-slate-700">
                    <div className="whitespace-pre-line">{blockerSummaries[c.campaign_id].summary}</div>
                    <div className="mt-1.5 font-semibold text-indigo-900">{blockerSummaries[c.campaign_id].handoff_nudge_draft}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
