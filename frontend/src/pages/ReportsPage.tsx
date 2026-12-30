import React, { useEffect, useState } from 'react';
import { BarChart3, Download } from 'lucide-react';
import { apiRequest } from '../api/client';

interface ReportMeta {
  code: string;
  label: string;
}

interface ReportResult {
  report_type: string;
  headers: string[];
  rows: string[][];
  count: number;
}

export const ReportsPage: React.FC = () => {
  const [catalog, setCatalog] = useState<ReportMeta[]>([]);
  const [selected, setSelected] = useState('inactive_with_access');
  const [result, setResult] = useState<ReportResult | null>(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    apiRequest<ReportMeta[]>('/reports/').then(setCatalog).catch(() => {});
  }, []);

  const runReport = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await apiRequest<ReportResult>(`/reports/${selected}/`);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Brak uprawnień do wygenerowania raportu.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <BarChart3 className="w-6 h-6 text-psp-red" /> Raporty
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Zestawienia audytowe i zarządcze z eksportem do CSV i XLSX.
        </p>
      </div>

      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <select className="input-field flex-1 min-w-[260px]" value={selected} onChange={(e) => setSelected(e.target.value)}>
          {catalog.map((r) => (
            <option key={r.code} value={r.code}>{r.label}</option>
          ))}
        </select>
        <button onClick={runReport} disabled={loading} className="btn-navy text-xs">
          {loading ? 'Generowanie...' : 'Wyświetl raport'}
        </button>
        <a href={`/api/v1/reports/${selected}/?export_format=csv`} className="btn-secondary text-xs">
          <Download className="w-3.5 h-3.5" /> CSV
        </a>
        <a href={`/api/v1/reports/${selected}/?export_format=xlsx`} className="btn-primary text-xs">
          <Download className="w-3.5 h-3.5" /> XLSX
        </a>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>
      )}

      {result && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 text-sm font-semibold">
            Wyniki ({result.count})
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  {result.headers.map((h) => (
                    <th key={h} className="table-head">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {result.rows.length === 0 ? (
                  <tr><td colSpan={result.headers.length} className="table-cell text-center text-slate-500">Brak danych.</td></tr>
                ) : (
                  result.rows.map((row, i) => (
                    <tr key={i}>
                      {row.map((val, j) => (
                        <td key={j} className="table-cell text-xs">{val || '—'}</td>
                      ))}
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
