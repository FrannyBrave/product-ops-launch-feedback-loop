import { useEffect, useState } from 'react';
import { Database, X, CheckCircle2, Clock } from 'lucide-react';
import { apiFetch } from '../api';

interface QueryMeta {
  query_id: string;
  title: string;
  domain: string;
  description: string;
  sql_path: string;
  bigquery_sql: string;
  bigquery_verified: boolean;
  verification_status: string;
  bigquery_job_id: string | null;
}

const STATUS_LABEL: Record<string, string> = {
  verified_current: 'BigQuery-verified (current SQL & data)',
  pending_revalidation_sql_changed: 'Corrected — pending BigQuery re-verification',
  pending_revalidation_data_changed: 'Data changed — pending re-verification',
  unverified: 'Not verified in BigQuery',
};

interface QueryExecResult {
  query_id: string;
  title: string;
  execution_engine: string;
  engine_badge: string;
  is_local_emulation: boolean;
  bigquery_sql: string;
  row_count: number;
  rows: Record<string, unknown>[];
}

export function SqlInspectorDrawer({
  open,
  initialQueryId,
  onClose,
}: {
  open: boolean;
  initialQueryId?: string;
  onClose: () => void;
}) {
  const [queries, setQueries] = useState<QueryMeta[]>([]);
  const [selectedId, setSelectedId] = useState<string>(initialQueryId || '01_qualified_pipeline_coverage');
  const [result, setResult] = useState<QueryExecResult | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (open) {
      apiFetch<{ queries: QueryMeta[] }>('/api/sql/queries').then((d) => setQueries(d.queries));
    }
  }, [open]);

  useEffect(() => {
    if (initialQueryId) setSelectedId(initialQueryId);
  }, [initialQueryId]);

  useEffect(() => {
    if (!open || !selectedId) return;
    setLoading(true);
    apiFetch<QueryExecResult>(`/api/sql/queries/${selectedId}`)
      .then((res) => setResult(res))
      .finally(() => setLoading(false));
  }, [open, selectedId]);

  if (!open) return null;

  const cols = result && result.rows.length > 0 ? Object.keys(result.rows[0]) : [];

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="flex h-full w-full max-w-4xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <Database className="h-5 w-5 text-indigo-600" />
            <div>
              <h2 className="text-base font-semibold text-slate-900">BigQuery Standard SQL Inspector</h2>
              <p className="text-xs text-slate-500">
                Allowlisted canonical warehouse queries · Local DuckDB execution transparently labeled vs. live BigQuery
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            aria-label="Close SQL Inspector"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid flex-1 grid-cols-12 overflow-hidden">
          <div className="col-span-4 overflow-y-auto border-r border-slate-200 bg-slate-50 p-3">
            <p className="mb-2 px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              10 Canonical Warehouse Queries
            </p>
            <div className="space-y-1">
              {queries.map((q) => (
                <button
                  key={q.query_id}
                  onClick={() => setSelectedId(q.query_id)}
                  className={`w-full rounded-lg px-3 py-2 text-left text-xs transition ${
                    selectedId === q.query_id
                      ? 'bg-indigo-600 text-white shadow-sm'
                      : 'text-slate-700 hover:bg-slate-200/70'
                  }`}
                >
                  <div className="font-semibold">{q.query_id.slice(0, 2)} · {q.domain}</div>
                  <div className={`mt-0.5 line-clamp-2 ${selectedId === q.query_id ? 'text-indigo-100' : 'text-slate-500'}`}>
                    {q.title}
                  </div>
                  <div className={`mt-0.5 text-[10px] ${q.bigquery_verified ? 'text-emerald-600' : 'text-amber-600'} ${selectedId === q.query_id ? '!text-white/90' : ''}`}>
                    {STATUS_LABEL[q.verification_status] ?? q.verification_status}
                  </div>
                </button>
              ))}
            </div>
          </div>

          <div className="col-span-8 flex flex-col overflow-y-auto p-5">
            {result && (
              <>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">{result.title}</h3>
                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                      result.is_local_emulation
                        ? 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'
                        : 'bg-emerald-50 text-emerald-800 ring-1 ring-emerald-200'
                    }`}
                  >
                    {result.is_local_emulation ? <Clock className="h-3.5 w-3.5" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
                    {result.engine_badge}
                  </span>
                </div>

                <div className="mb-4 rounded-lg bg-slate-900 p-3.5">
                  <div className="mb-1.5 flex items-center justify-between text-[11px] text-slate-400">
                    <span>sql/bigquery/{result.query_id}.sql</span>
                    <span>BigQuery Standard SQL</span>
                  </div>
                  <pre className="max-h-56 overflow-auto font-mono text-[11px] leading-relaxed text-emerald-300">
                    {result.bigquery_sql}
                  </pre>
                </div>

                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold text-slate-700">
                    Query Result Preview ({result.row_count} rows)
                  </span>
                  {loading && <span className="text-xs text-indigo-600">Running query…</span>}
                </div>

                <div className="overflow-x-auto rounded-lg border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        {cols.map((c) => (
                          <th key={c} className="whitespace-nowrap px-3 py-2 font-semibold text-slate-600">
                            {c}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {result.rows.slice(0, 15).map((row, idx) => (
                        <tr key={idx} className="hover:bg-slate-50">
                          {cols.map((c) => (
                            <td key={c} className="whitespace-nowrap px-3 py-1.5 font-mono text-[11px] text-slate-700">
                              {String(row[c] ?? '—')}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
