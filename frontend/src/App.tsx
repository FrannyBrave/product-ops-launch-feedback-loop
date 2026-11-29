import { useEffect, useState } from 'react';
import {
  BarChart3,
  Database,
  FlaskConical,
  Layers,
  RotateCcw,
  Rocket,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { apiFetch } from './api';
import { SqlInspectorDrawer } from './components/SqlInspectorDrawer';
import { CommandPipelineView } from './views/CommandPipelineView';
import { DemandGenView } from './views/DemandGenView';
import { CampaignMediaView } from './views/CampaignMediaView';
import { ExperimentLabView } from './views/ExperimentLabView';
import { ProductIntelView } from './views/ProductIntelView';

type ViewKey = 'command' | 'demand' | 'campaigns' | 'experiments' | 'product';

interface MetaInfo {
  product: string;
  company: string;
  affiliation_notice: string;
  demo_mode: string;
  analytics_backend: string;
  session_model: string;
}

const NAV_ITEMS: { key: ViewKey; label: string; subtitle: string; icon: typeof BarChart3 }[] = [
  { key: 'command', label: 'Command & Pipeline', subtitle: 'KPIs, Funnel & Expansion', icon: BarChart3 },
  { key: 'demand', label: 'AI Demand Gen', subtitle: 'ICP, Signals & Approval', icon: Sparkles },
  { key: 'campaigns', label: 'Campaigns & Media', subtitle: 'Simulator & Signed-to-Live', icon: Rocket },
  { key: 'experiments', label: 'Experimentation Lab', subtitle: 'Stats & Causal Guardrails', icon: FlaskConical },
  { key: 'product', label: 'Product Intelligence', subtitle: 'Triage, RICE & Briefings', icon: Layers },
];

export default function App() {
  const [view, setView] = useState<ViewKey>('command');
  const [meta, setMeta] = useState<MetaInfo | null>(null);
  const [sqlOpen, setSqlOpen] = useState(false);
  const [sqlQueryId, setSqlQueryId] = useState<string>('01_qualified_pipeline_coverage');
  const [resetting, setResetting] = useState(false);

  const loadMeta = () => apiFetch<MetaInfo>('/api/meta').then(setMeta);

  useEffect(() => {
    loadMeta();
  }, []);

  const handleInspectSql = (qid: string) => {
    setSqlQueryId(qid);
    setSqlOpen(true);
  };

  const handleResetSession = async () => {
    setResetting(true);
    try {
      await apiFetch('/api/session/reset', { method: 'POST' });
      window.location.reload();
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-200 bg-slate-900 text-slate-100 md:flex">
        <div className="border-b border-slate-800 px-5 py-4">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500 font-bold text-white">
              GP
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight">GrowthPilot AI</div>
              <div className="text-[11px] text-slate-400">Meridian Travel Media</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = view === item.key;
            return (
              <button
                key={item.key}
                onClick={() => setView(item.key)}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition ${
                  active ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <div>
                  <div className="text-xs font-semibold">{item.label}</div>
                  <div className={`text-[10px] ${active ? 'text-indigo-200' : 'text-slate-400'}`}>{item.subtitle}</div>
                </div>
              </button>
            );
          })}
        </nav>

        <div className="space-y-2 border-t border-slate-800 p-4">
          <button
            onClick={() => handleInspectSql('01_qualified_pipeline_coverage')}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg bg-slate-800 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700"
          >
            <Database className="h-3.5 w-3.5 text-emerald-400" /> BigQuery SQL Inspector
          </button>
          <button
            disabled={resetting}
            onClick={handleResetSession}
            className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-700 px-3 py-1.5 text-[11px] text-slate-300 hover:bg-slate-800"
          >
            <RotateCcw className="h-3 w-3" /> Reset Demo Session
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Persistent Public Demo Safety Banner */}
        <header className="border-b border-indigo-200 bg-indigo-950 px-5 py-2.5 text-xs text-indigo-100">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
              <span>
                <strong>Public Demo Mode ({meta?.demo_mode || 'replay'}):</strong> Fictional <strong>Meridian Travel Media</strong> synthetic data · Zero visitor API keys · External outreach disabled · Session isolated.
              </span>
            </div>
            <span className="rounded bg-indigo-900 px-2 py-0.5 font-mono text-[10px] text-indigo-200">
              SQL: {meta?.analytics_backend === 'bigquery' ? 'Live BigQuery' : 'DuckDB Local (BigQuery Standard SQL)'}
            </span>
          </div>
        </header>

        {/* Mobile Nav */}
        <div className="flex gap-1 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 md:hidden">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.key}
              onClick={() => setView(item.key)}
              className={`whitespace-nowrap rounded-lg px-2.5 py-1.5 text-xs font-semibold ${
                view === item.key ? 'bg-indigo-600 text-white' : 'bg-slate-100 text-slate-700'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="mx-auto w-full max-w-7xl flex-1 p-5 md:p-7">
          {view === 'command' && <CommandPipelineView onInspectSql={handleInspectSql} />}
          {view === 'demand' && <DemandGenView />}
          {view === 'campaigns' && <CampaignMediaView onInspectSql={handleInspectSql} />}
          {view === 'experiments' && <ExperimentLabView onInspectSql={handleInspectSql} />}
          {view === 'product' && <ProductIntelView onInspectSql={handleInspectSql} />}
        </main>

        <footer className="border-t border-slate-200 bg-white px-6 py-3 text-center text-[11px] text-slate-500">
          {meta?.affiliation_notice ||
            'Independent concept portfolio platform using 100% synthetic data. Not affiliated with Hopper or any real advertiser.'}
        </footer>
      </div>

      <SqlInspectorDrawer open={sqlOpen} initialQueryId={sqlQueryId} onClose={() => setSqlOpen(false)} />
    </div>
  );
}
