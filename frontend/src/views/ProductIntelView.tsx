import { useEffect, useState } from 'react';
import { AlertOctagon, CheckCircle2, Code2, FileText, Layers, MessageSquarePlus } from 'lucide-react';
import { apiFetch, fmtUsd } from '../api';

interface FeedbackItem {
  feedback_id: string;
  account_id: string;
  account_name: string;
  submitted_by: string;
  submitted_by_team: string;
  feedback_type: string;
  product_area: string;
  urgency: string;
  escalate_now: boolean;
  needs_clarification: boolean;
  clarifying_question: string;
  feedback_text: string;
  routed_owner: string;
  routed_slack: string;
}

interface Theme {
  theme_id: string;
  theme_name: string;
  product_area: string;
  mention_count: number;
  distinct_account_count: number;
  distinct_accounts: string[];
  total_revenue_exposure_usd: number;
}

interface RoadmapOpp {
  product_opp_id: string;
  title: string;
  product_area: string;
  status: string;
  reach: number;
  impact: number;
  confidence: number;
  effort: number;
  rice_score: number;
  distinct_accounts: number;
  linked_open_pipeline_usd: number;
  linked_trailing_spend_usd: number;
  total_revenue_exposure_usd: number;
  session_modified: boolean;
}

interface ReleaseBriefing {
  release_id: string;
  release: string;
  release_date: string;
  draft_banner: string;
  validation_warnings: string[];
  validation_summary: {
    internal_only_change_ids: string[];
    internal_only_excluded_from_customer_notes: string[];
    internal_only_leaked_ids: string[];
    needs_info_change_ids: string[];
    check_scope: string;
  };
  provenance: { mode: string; badge: string };
  approval: { approved: boolean; approved_at: string | null };
  result: {
    customer_release_notes: { change_id: string; headline: string; summary: string }[];
    briefings: Record<string, { change_id: string; title: string; what_changed: string; why_it_matters: string; action_for_team: string }[]>;
    needs_info: { change_id: string; title: string; missing: string; question_for_pm: string }[];
  };
}

export function ProductIntelView({ onInspectSql }: { onInspectSql: (qid: string) => void }) {
  const [subtab, setSubtab] = useState<'feedback' | 'roadmap' | 'releases'>('feedback');
  const [fbData, setFbData] = useState<{
    total_items: number;
    escalations: FeedbackItem[];
    clarifications: FeedbackItem[];
    themes: Theme[];
    items: FeedbackItem[];
  } | null>(null);
  const [roadmap, setRoadmap] = useState<RoadmapOpp[]>([]);
  const [releases, setReleases] = useState<ReleaseBriefing[]>([]);
  const [briefingTeam, setBriefingTeam] = useState<'sales' | 'ad_ops' | 'support'>('sales');

  // Session feedback submission form
  const [newAcc, setNewAcc] = useState('ACC-008');
  const [newArea, setNewArea] = useState('Ad Ops & Trafficking');
  const [newText, setNewText] = useState('');
  const [newEscalate, setNewEscalate] = useState(false);

  const loadAll = () => {
    apiFetch<typeof fbData>('/api/product/feedback').then(setFbData);
    apiFetch<{ opportunities: RoadmapOpp[] }>('/api/product/roadmap').then((d) => setRoadmap(d.opportunities));
    apiFetch<{ releases: ReleaseBriefing[] }>('/api/product/releases').then((d) => setReleases(d.releases));
  };

  useEffect(() => {
    loadAll();
  }, []);

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newText.trim().length < 5) return;
    await apiFetch('/api/product/feedback', {
      method: 'POST',
      body: JSON.stringify({
        account_id: newAcc,
        submitted_by: 'Demo Visitor (Sales)',
        submitted_by_team: 'Sales',
        feedback_type: newEscalate ? 'bug' : 'feature_request',
        product_area: newArea,
        urgency: newEscalate ? 'high' : 'medium',
        escalate_now: newEscalate,
        product_opp_id: newArea === 'Ad Ops & Trafficking' ? 'POPP-01' : '',
        feedback_text: newText,
      }),
    });
    setNewText('');
    setNewEscalate(false);
    loadAll();
  };

  const bumpImpact = async (opp: RoadmapOpp) => {
    const nextImpact = opp.impact >= 3.0 ? 2.0 : 3.0;
    await apiFetch(`/api/product/roadmap/${opp.product_opp_id}`, {
      method: 'PATCH',
      body: JSON.stringify({
        reach: opp.reach,
        impact: nextImpact,
        confidence: opp.confidence,
        effort: opp.effort,
        status: opp.status,
      }),
    });
    loadAll();
  };

  const toggleReleaseApproval = async (rel: ReleaseBriefing) => {
    await apiFetch(`/api/product/releases/${rel.release_id}/approve`, {
      method: 'POST',
      body: JSON.stringify({ approved: !rel.approval.approved }),
    });
    loadAll();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Product Intelligence & Revenue Roadmap</h1>
          <p className="text-xs text-slate-500">
            Evolved Product Ops loop: deterministic routing, distinct-account theme counts, ESCALATE NOW safety, revenue-linked RICE, and DRAFT briefings.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => setSubtab('feedback')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              subtab === 'feedback' ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <MessageSquarePlus className="h-3.5 w-3.5" /> Feedback & Themes
          </button>
          <button
            onClick={() => setSubtab('roadmap')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              subtab === 'roadmap' ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <Layers className="h-3.5 w-3.5" /> Revenue-Linked RICE
          </button>
          <button
            onClick={() => setSubtab('releases')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
              subtab === 'releases' ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            <FileText className="h-3.5 w-3.5" /> Release Briefings
          </button>
        </div>
      </div>

      {subtab === 'feedback' && fbData && (
        <div className="space-y-5">
          {/* ESCALATE NOW alert banner */}
          {fbData.escalations.length > 0 && (
            <div className="rounded-xl border border-rose-300 bg-rose-50 p-4">
              <div className="flex items-center gap-2 text-xs font-bold text-rose-900">
                <AlertOctagon className="h-4 w-4 text-rose-600" />
                ESCALATE NOW — Production Outage Bypassing Weekly Digest ({fbData.escalations.length})
              </div>
              {fbData.escalations.map((esc) => (
                <div key={esc.feedback_id} className="mt-2 rounded-lg bg-white p-3 text-xs text-slate-800 shadow-xs">
                  <strong>
                    [{esc.feedback_id}] {esc.account_name}
                  </strong>{' '}
                  → {esc.routed_owner} ({esc.routed_slack}): {esc.feedback_text}
                </div>
              ))}
            </div>
          )}

          {/* Recurring Themes with Distinct Account Counts & Revenue Exposure */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">
              Recurring Themes (Distinct Accounts Counted Deterministically in Code)
            </h2>
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-3 py-2 font-semibold">Theme / Opportunity</th>
                    <th className="px-3 py-2 font-semibold">Product Area</th>
                    <th className="px-3 py-2 font-semibold">Mentions</th>
                    <th className="px-3 py-2 font-semibold">Distinct Accounts</th>
                    <th className="px-3 py-2 font-semibold">Linked Revenue Exposure</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {fbData.themes.map((t) => (
                    <tr key={t.theme_id}>
                      <td className="px-3 py-2 font-semibold text-slate-900">{t.theme_name}</td>
                      <td className="px-3 py-2 text-slate-600">{t.product_area}</td>
                      <td className="px-3 py-2">{t.mention_count}</td>
                      <td className="px-3 py-2">
                        <span className="font-bold text-indigo-700">{t.distinct_account_count}</span>{' '}
                        <span className="text-[11px] text-slate-500">({t.distinct_accounts.join(', ')})</span>
                      </td>
                      <td className="px-3 py-2 font-bold text-emerald-700">{fmtUsd(t.total_revenue_exposure_usd)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Interactive Intake Form (Session Scoped) */}
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
            <form onSubmit={submitFeedback} className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-5">
              <h3 className="text-sm font-semibold text-slate-900">Test Deterministic Intake & Routing (Session-Local)</h3>
              <div className="grid grid-cols-2 gap-2">
                <select value={newAcc} onChange={(e) => setNewAcc(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs">
                  <option value="ACC-008">Azure Bay Resorts</option>
                  <option value="ACC-007">AeroNova Airlines</option>
                  <option value="ACC-001">Visit Cascadia Tourism</option>
                  <option value="ACC-010">Harborline Cruises</option>
                </select>
                <select value={newArea} onChange={(e) => setNewArea(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs">
                  <option value="Ad Ops & Trafficking">Ad Ops & Trafficking</option>
                  <option value="Campaign Buying">Campaign Buying</option>
                  <option value="Reporting & Attribution">Reporting & Attribution</option>
                  <option value="Targeting & Audience Data">Targeting & Audience Data</option>
                  <option value="Unclear">Unclear (routes to manual review)</option>
                </select>
              </div>
              <textarea
                rows={3}
                placeholder="Enter synthetic customer feedback to see deterministic routing & clarifying-question guardrails…"
                value={newText}
                onChange={(e) => setNewText(e.target.value)}
                className="w-full rounded-lg border border-slate-300 p-2 text-xs"
              />
              <div className="flex items-center justify-between">
                <label className="flex items-center gap-1.5 text-xs text-rose-700">
                  <input type="checkbox" checked={newEscalate} onChange={(e) => setNewEscalate(e.target.checked)} />
                  Flag as urgent production outage (ESCALATE NOW)
                </label>
                <button type="submit" className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                  Submit & Route
                </button>
              </div>
            </form>

            <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-4 lg:col-span-7">
              <h3 className="text-sm font-semibold text-amber-900">
                Unclear Items → Clarifying Questions ({fbData.clarifications.length})
              </h3>
              <p className="mb-2 text-[11px] text-amber-800">
                &quot;Flag, don&apos;t guess&quot;: vague submissions route to Product Ops manual review with a specific question back to the submitter.
              </p>
              <div className="space-y-2">
                {fbData.clarifications.map((c) => (
                  <div key={c.feedback_id} className="rounded-lg border border-amber-200 bg-white p-2.5 text-xs">
                    <div className="font-semibold text-slate-900">
                      [{c.feedback_id}] {c.account_name} · Submitted by {c.submitted_by} → {c.routed_owner}
                    </div>
                    <p className="mt-1 italic text-slate-600">&ldquo;{c.feedback_text}&rdquo;</p>
                    <p className="mt-1 text-indigo-800">
                      <strong>Follow-up question:</strong> {c.clarifying_question}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {subtab === 'roadmap' && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-3 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Revenue-Linked RICE Prioritization Roadmap</h2>
              <p className="text-xs text-slate-500">
                Deterministic RICE = (Reach × Impact × Confidence) / Effort, shown with distinct-account revenue exposure (open pipeline +
                Feb–Nov 2026 delivered spend). Exposure is not incremental impact and is non-additive across opportunities.
              </p>
            </div>
            <button onClick={() => onInspectSql('10_product_feedback_revenue_impact')} className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline">
              <Code2 className="h-3.5 w-3.5" /> Inspect SQL
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
              <thead className="bg-slate-50 text-slate-600">
                <tr>
                  <th className="px-3 py-2 font-semibold">Opportunity</th>
                  <th className="px-3 py-2 font-semibold">Area</th>
                  <th className="px-3 py-2 font-semibold">Status</th>
                  <th className="px-3 py-2 font-semibold">R / I / C / E</th>
                  <th className="px-3 py-2 font-semibold">RICE</th>
                  <th className="px-3 py-2 font-semibold">Accounts</th>
                  <th className="px-3 py-2 font-semibold">Revenue Exposure</th>
                  <th className="px-3 py-2 font-semibold">Session Test</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {roadmap.map((r) => (
                  <tr key={r.product_opp_id} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-semibold text-slate-900">{r.title}</td>
                    <td className="px-3 py-2.5 text-slate-600">{r.product_area}</td>
                    <td className="px-3 py-2.5">
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">{r.status}</span>
                    </td>
                    <td className="px-3 py-2.5 font-mono text-[11px]">
                      {r.reach} / {r.impact} / {r.confidence} / {r.effort}
                    </td>
                    <td className="px-3 py-2.5 font-bold text-indigo-700">{r.rice_score}</td>
                    <td className="px-3 py-2.5">{r.distinct_accounts}</td>
                    <td className="px-3 py-2.5 font-bold text-emerald-700">{fmtUsd(r.total_revenue_exposure_usd)}</td>
                    <td className="px-3 py-2.5">
                      <button
                        onClick={() => bumpImpact(r)}
                        className="rounded border border-slate-300 px-2 py-0.5 text-[10px] font-medium hover:bg-slate-100"
                      >
                        Toggle Impact
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {subtab === 'releases' &&
        releases.map((rel) => (
          <div key={rel.release_id} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Release {rel.release} ({rel.release_date}) — Enablement & Briefings
                </h2>
                <p className="text-xs text-slate-500">
                  {rel.validation_summary.internal_only_change_ids.length === 0
                    ? 'No internal-only changes in this release.'
                    : rel.validation_summary.internal_only_leaked_ids.length > 0
                    ? `WARNING: internal-only change(s) ${rel.validation_summary.internal_only_leaked_ids.join(', ')} appear in customer notes.`
                    : `Internal-only change(s) ${rel.validation_summary.internal_only_excluded_from_customer_notes.join(', ')} not present in customer release notes (ID check).`}{' '}
                  {rel.validation_summary.needs_info_change_ids.length > 0 &&
                    `Needs Info: ${rel.validation_summary.needs_info_change_ids.join(', ')}.`}
                </p>
                <p className="text-[10px] text-slate-400">{rel.validation_summary.check_scope}</p>
                <span className="mt-1 inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
                  {rel.provenance.badge}
                </span>
              </div>
              <button
                onClick={() => toggleReleaseApproval(rel)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold ${
                  rel.approval.approved ? 'bg-emerald-600 text-white' : 'border border-amber-300 bg-amber-50 text-amber-900'
                }`}
              >
                <CheckCircle2 className="h-4 w-4" />
                {rel.approval.approved ? 'Approved in Session' : 'Approve DRAFT Briefings'}
              </button>
            </div>

            <div
              className={`rounded-lg border px-3 py-2 text-xs font-semibold ${
                rel.approval.approved
                  ? 'border-emerald-300 bg-emerald-50 text-emerald-900'
                  : 'border-amber-300 bg-amber-50 text-amber-900'
              }`}
            >
              {rel.approval.approved
                ? 'APPROVED IN SESSION — Ready for internal review/export (external publishing disabled in demo mode).'
                : rel.draft_banner}{' '}
              · Deterministic Validation Warnings: {rel.validation_warnings.length}
            </div>

            {rel.result.needs_info.length > 0 && (
              <div className="rounded-lg border border-rose-200 bg-rose-50/50 p-3 text-xs">
                <div className="font-bold text-rose-900">Needs Info Before Sending ({rel.result.needs_info.length})</div>
                {rel.result.needs_info.map((n) => (
                  <p key={n.change_id} className="mt-1 text-rose-800">
                    <strong>{n.change_id} ({n.title}):</strong> Missing {n.missing}. <em>PM Question:</em> {n.question_for_pm}
                  </p>
                ))}
              </div>
            )}

            <div className="flex items-center gap-2 border-b border-slate-200 pb-2">
              {(['sales', 'ad_ops', 'support'] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setBriefingTeam(t)}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold uppercase ${
                    briefingTeam === t ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-700'
                  }`}
                >
                  {t.replace('_', ' ')} Briefing
                </button>
              ))}
            </div>

            <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
              {(rel.result.briefings[briefingTeam] || []).map((b) => (
                <div key={b.change_id} className="rounded-lg border border-slate-200 bg-slate-50/60 p-3 text-xs">
                  <div className="font-bold text-slate-900">
                    {b.title} ({b.change_id})
                  </div>
                  <p className="mt-1 text-slate-700">
                    <strong>What changed:</strong> {b.what_changed}
                  </p>
                  <p className="mt-1 text-slate-700">
                    <strong>Why it matters:</strong> {b.why_it_matters}
                  </p>
                  <p className="mt-1 text-indigo-800">
                    <strong>Action:</strong> {b.action_for_team}
                  </p>
                </div>
              ))}
            </div>
          </div>
        ))}
    </div>
  );
}
