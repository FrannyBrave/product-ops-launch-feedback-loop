import { useEffect, useState } from 'react';
import { CheckCircle2, ShieldAlert, Sparkles, XCircle, SlidersHorizontal } from 'lucide-react';
import { apiFetch, fmtPct, fmtUsd } from '../api';

interface Signal {
  signal_id: string;
  signal_type: string;
  signal_date: string;
  evidence_text: string;
  strength_score: number;
}

interface AccountRow {
  account_id: string;
  account_name: string;
  vertical: string;
  account_status: string;
  annual_media_potential_usd: number;
  segment_name: string;
  avg_yoy_search_growth: number;
  signal_count: number;
  realized_spend_usd: number;
  owner_rep: string;
  signals: Signal[];
  icp: {
    icp_score: number;
    recommended_tier: string;
    has_sufficient_evidence: boolean;
  };
  outreach_approval_status: string;
}

interface BriefResponse {
  account_id: string;
  draft_id: string;
  contact_name: string;
  contact_role: string;
  approval_status: string;
  draft_banner: string;
  payload: {
    executive_summary: string;
    signal_interpretations: { signal_id: string; commercial_implication: string }[];
    missing_evidence: string[];
    qualification_rationale: string;
    email_subject: string;
    email_draft: string;
    linkedin_draft: string;
    follow_up_recommendation: string;
  };
  validation_warnings: string[];
  provenance: { badge: string; mode: string };
}

export function DemandGenView() {
  const [accounts, setAccounts] = useState<AccountRow[]>([]);
  const [statusFilter, setStatusFilter] = useState('Prospect');
  const [weights, setWeights] = useState({
    vertical_fit: 0.25,
    search_demand_spike: 0.30,
    budget_potential: 0.25,
    signal_recency: 0.20,
  });
  const [selectedId, setSelectedId] = useState<string>('ACC-001');
  const [brief, setBrief] = useState<BriefResponse | null>(null);
  const [emailSubject, setEmailSubject] = useState('');
  const [emailDraft, setEmailDraft] = useState('');
  const [linkedinDraft, setLinkedinDraft] = useState('');
  const [saving, setSaving] = useState(false);

  const loadAccounts = async () => {
    const q = statusFilter === 'All' ? '' : `?status=${encodeURIComponent(statusFilter)}`;
    const data = await apiFetch<{ accounts: AccountRow[]; icp_weights: typeof weights }>(`/api/demand/accounts${q}`);
    setAccounts(data.accounts);
    setWeights(data.icp_weights);
  };

  useEffect(() => {
    loadAccounts();
  }, [statusFilter]);

  useEffect(() => {
    if (!selectedId) return;
    apiFetch<BriefResponse>(`/api/demand/accounts/${selectedId}/brief`, { method: 'POST' }).then((b) => {
      setBrief(b);
      setEmailSubject(b.payload.email_subject);
      setEmailDraft(b.payload.email_draft);
      setLinkedinDraft(b.payload.linkedin_draft);
    });
  }, [selectedId]);

  const applyWeights = async () => {
    await apiFetch('/api/demand/icp-weights', {
      method: 'PUT',
      body: JSON.stringify(weights),
    });
    await loadAccounts();
  };

  const handleDecision = async (status: 'approved_for_export' | 'rejected' | 'draft') => {
    if (!brief) return;
    setSaving(true);
    try {
      await apiFetch(`/api/demand/outreach/${brief.draft_id}/decision`, {
        method: 'POST',
        body: JSON.stringify({
          account_id: brief.account_id,
          status,
          email_subject: emailSubject,
          email_draft: emailDraft,
          linkedin_draft: linkedinDraft,
        }),
      });
      setBrief({ ...brief, approval_status: status });
      await loadAccounts();
    } finally {
      setSaving(false);
    }
  };

  const selectedAcc = accounts.find((a) => a.account_id === selectedId);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">AI Demand Generation Studio</h1>
          <p className="text-xs text-slate-500">
            Deterministic ICP prioritization + evidence-cited account research + mandatory human approval gate (external sending disabled).
          </p>
        </div>
        <div className="flex items-center gap-2">
          {['Prospect', 'In Pipeline', 'All'].map((s) => (
            <button
              key={s}
              onClick={() => setStatusFilter(s)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                statusFilter === s ? 'bg-indigo-600 text-white' : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {s}
            </button>
          ))}
        </div>
      </div>

      {/* ICP Weight Configurator */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-800">
            <SlidersHorizontal className="h-4 w-4 text-indigo-600" />
            Deterministic ICP Weighting Controls (Session-Isolated)
          </div>
          <button
            onClick={applyWeights}
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Recalculate ICP Ranks
          </button>
        </div>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          {(
            [
              ['vertical_fit', 'Vertical Fit'],
              ['search_demand_spike', 'Search Demand Spike'],
              ['budget_potential', 'Budget Potential'],
              ['signal_recency', 'Signal Recency'],
            ] as const
          ).map(([key, label]) => (
            <label key={key} className="block text-xs">
              <div className="mb-1 flex justify-between text-slate-600">
                <span>{label}</span>
                <span className="font-mono font-semibold text-slate-900">{Math.round(weights[key] * 100)}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={Math.round(weights[key] * 100)}
                onChange={(e) => setWeights({ ...weights, [key]: Number(e.target.value) / 100 })}
                className="w-full accent-indigo-600"
              />
            </label>
          ))}
        </div>
      </div>

      {/* Main Split: Prioritized Accounts vs Research Brief & Approval Gate */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:col-span-5">
          <h2 className="mb-3 text-sm font-semibold text-slate-900">Prioritized Accounts ({accounts.length})</h2>
          <div className="max-h-[640px] space-y-2 overflow-y-auto pr-1">
            {accounts.map((acc) => (
              <button
                key={acc.account_id}
                onClick={() => setSelectedId(acc.account_id)}
                className={`w-full rounded-lg border p-3 text-left transition ${
                  selectedId === acc.account_id
                    ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500'
                    : 'border-slate-200 hover:bg-slate-50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900">{acc.account_name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                      acc.icp.recommended_tier === 'Tier A'
                        ? 'bg-emerald-100 text-emerald-800'
                        : acc.icp.recommended_tier === 'Tier B'
                        ? 'bg-indigo-100 text-indigo-800'
                        : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {acc.icp.recommended_tier} · {acc.icp.icp_score}
                  </span>
                </div>
                <div className="mt-1 flex flex-wrap items-center justify-between gap-1 text-[11px] text-slate-500">
                  <span>{acc.vertical} · {fmtUsd(acc.annual_media_potential_usd)}/yr</span>
                  <span>Search {fmtPct(acc.avg_yoy_search_growth, 0)} YoY · {acc.signal_count} signals</span>
                </div>
                <div className="mt-1.5 flex items-center justify-between">
                  {!acc.icp.has_sufficient_evidence ? (
                    <span className="text-[10px] font-semibold text-amber-700">Sparse evidence — flag, don&apos;t guess</span>
                  ) : (
                    <span className="text-[10px] text-slate-500">Segment: {acc.segment_name.slice(0, 32)}…</span>
                  )}
                  {acc.outreach_approval_status !== 'not_drafted' && (
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        acc.outreach_approval_status === 'approved_for_export'
                          ? 'bg-emerald-100 text-emerald-800'
                          : acc.outreach_approval_status === 'rejected'
                          ? 'bg-rose-100 text-rose-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {acc.outreach_approval_status.replaceAll('_', ' ')}
                    </span>
                  )}
                </div>
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-4 lg:col-span-7">
          {brief && (
            <>
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Sparkles className="h-4 w-4 text-indigo-600" />
                    <h2 className="text-sm font-bold text-slate-900">
                      Account Research Brief — {selectedAcc?.account_name || brief.account_id}
                    </h2>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700">
                    {brief.provenance.badge}
                  </span>
                </div>

                <p className="text-xs leading-relaxed text-slate-700">{brief.payload.executive_summary}</p>
                <p className="mt-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700">
                  <strong>Qualification Rationale:</strong> {brief.payload.qualification_rationale}
                </p>

                {brief.payload.signal_interpretations.length > 0 && (
                  <div className="mt-3">
                    <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Cited Buying Signals
                    </h3>
                    <div className="space-y-1.5">
                      {brief.payload.signal_interpretations.map((s) => (
                        <div key={s.signal_id} className="rounded-lg border border-slate-200 px-3 py-2 text-xs text-slate-700">
                          <span className="mr-1.5 rounded bg-indigo-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-800">
                            {s.signal_id}
                          </span>
                          {s.commercial_implication}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {brief.payload.missing_evidence.length > 0 && (
                  <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 p-3">
                    <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                      <ShieldAlert className="h-4 w-4" /> Missing Evidence (Flagged, Not Guessed)
                    </div>
                    <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs text-amber-800">
                      {brief.payload.missing_evidence.map((m, i) => (
                        <li key={i}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>

              {/* Human Approval Gate for Outreach Drafts */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div
                  className={`mb-3 rounded-lg border px-3 py-2 text-xs font-semibold ${
                    brief.approval_status === 'approved_for_export'
                      ? 'border-emerald-300 bg-emerald-50 text-emerald-900'
                      : brief.approval_status === 'rejected'
                      ? 'border-rose-300 bg-rose-50 text-rose-900'
                      : 'border-amber-300 bg-amber-50 text-amber-900'
                  }`}
                >
                  {brief.approval_status === 'approved_for_export'
                    ? 'APPROVED FOR EXPORT (Session-Local) — External message transmission remains disabled.'
                    : brief.approval_status === 'rejected'
                    ? 'REJECTED (Session-Local) — Draft held from export.'
                    : brief.draft_banner}
                </div>

                <div className="mb-3 flex items-center justify-between text-xs text-slate-600">
                  <span>
                    Target Contact: <strong className="text-slate-900">{brief.contact_name}</strong> ({brief.contact_role})
                  </span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold uppercase ${
                      brief.approval_status === 'approved_for_export'
                        ? 'bg-emerald-100 text-emerald-800'
                        : brief.approval_status === 'rejected'
                        ? 'bg-rose-100 text-rose-800'
                        : 'bg-amber-100 text-amber-800'
                    }`}
                  >
                    Status: {brief.approval_status.replaceAll('_', ' ')}
                  </span>
                </div>

                <div className="space-y-3">
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">Email Subject (Editable Draft)</label>
                    <input
                      value={emailSubject}
                      onChange={(e) => setEmailSubject(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-800"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">Email Draft (Inline Citations Required)</label>
                    <textarea
                      rows={5}
                      value={emailDraft}
                      onChange={(e) => setEmailDraft(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 p-2.5 text-xs leading-relaxed text-slate-800"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[11px] font-semibold text-slate-600">LinkedIn Draft</label>
                    <textarea
                      rows={2}
                      value={linkedinDraft}
                      onChange={(e) => setLinkedinDraft(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 p-2.5 text-xs text-slate-800"
                    />
                  </div>
                  <div className="rounded-lg bg-slate-50 p-2.5 text-xs text-slate-600">
                    <strong className="text-slate-800">Recommended Follow-Up Cadence:</strong> {brief.payload.follow_up_recommendation}
                  </div>
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                  <span className="text-[11px] text-slate-500">
                    No SMTP or LinkedIn API connected — approval marks draft ready for manual rep export.
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      disabled={saving}
                      onClick={() => handleDecision('rejected')}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                    >
                      <XCircle className="h-3.5 w-3.5" /> Reject Draft
                    </button>
                    <button
                      disabled={saving}
                      onClick={() => handleDecision('approved_for_export')}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve for Export
                    </button>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
