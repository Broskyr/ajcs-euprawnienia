import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Download, Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { OrganizationalUnit, PaginatedResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface MatrixCellEntry {
  id: string;
  role_id: string;
  role_name: string;
  is_privileged: boolean;
  status: string;
  status_display: string;
  account_identifier: string;
  granted_at: string;
  valid_until: string | null;
  grant_basis: string;
  request_number: string | null;
}

interface MatrixData {
  systems: { id: string; code: string; name: string }[];
  rows: {
    user_id: string;
    display_name: string;
    username: string;
    position: string;
    org_unit_short: string;
    is_active: boolean;
    cells: Record<string, MatrixCellEntry[]>;
  }[];
}

export const MatrixPage: React.FC = () => {
  const [data, setData] = useState<MatrixData | null>(null);
  const [orgUnits, setOrgUnits] = useState<OrganizationalUnit[]>([]);
  const [orgUnit, setOrgUnit] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [selected, setSelected] = useState<{ userId: string; user: string; systemId: string; system: string; entries: MatrixCellEntry[] } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<PaginatedResponse<OrganizationalUnit>>('/org-units/')
      .then((res) => setOrgUnits(res.results || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (orgUnit) params.set('org_unit', orgUnit);
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('status', statusFilter);
    apiRequest<MatrixData>(`/matrix/?${params.toString()}`)
      .then(setData)
      .finally(() => setLoading(false));
  }, [orgUnit, search, statusFilter]);

  const exportUrl = (fmt: 'xlsx' | 'csv') => {
    const params = new URLSearchParams();
    params.set('export_format', fmt);
    if (orgUnit) params.set('org_unit', orgUnit);
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('status', statusFilter);
    return `/api/v1/matrix/export/?${params.toString()}`;
  };

  const cellColor = (entries: MatrixCellEntry[]) => {
    if (entries.some((e) => e.status === 'EXPIRED_NOT_REVOKED')) return 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300';
    if (entries.some((e) => e.status === 'TO_VERIFY' || e.status === 'PENDING_REVOCATION')) return 'bg-orange-100 text-orange-800 dark:bg-orange-900/40 dark:text-orange-300';
    if (entries.some((e) => e.status === 'EXPIRING')) return 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300';
    return 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300';
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Macierz uprawnień</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Zestawienie osoby × systemy. Kliknij komórkę, aby zobaczyć role, podstawę nadania i terminy ważności.
          </p>
        </div>
        <div className="flex gap-2">
          <a href={exportUrl('csv')} className="btn-secondary text-xs">
            <Download className="w-3.5 h-3.5" /> CSV
          </a>
          <a href={exportUrl('xlsx')} className="btn-primary text-xs">
            <Download className="w-3.5 h-3.5" /> XLSX
          </a>
        </div>
      </div>

      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj osoby lub stanowiska..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input-field w-auto min-w-[180px]" value={orgUnit} onChange={(e) => setOrgUnit(e.target.value)}>
          <option value="">Wszystkie komórki</option>
          {orgUnits.map((ou) => (
            <option key={ou.id} value={ou.id}>{ou.short_name} – {ou.name}</option>
          ))}
        </select>
        <select className="input-field w-auto min-w-[180px]" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">Wszystkie nieodebrane</option>
          <option value="ACTIVE">Aktywne</option>
          <option value="EXPIRING">Wygasające</option>
          <option value="EXPIRED_NOT_REVOKED">Wygasłe – nieodebrane</option>
          <option value="TO_VERIFY">Do weryfikacji</option>
          <option value="PENDING_REVOCATION">Oczekujące na odebranie</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          {loading || !data ? (
            <div className="p-6 text-sm text-slate-500 text-center">Ładowanie macierzy...</div>
          ) : (
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="table-head sticky left-0 z-10 min-w-[220px]">Osoba / komórka</th>
                  {data.systems.map((sys) => (
                    <th key={sys.id} className="table-head text-center min-w-[100px]">{sys.name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={row.user_id}>
                    <td className="table-cell sticky left-0 bg-white dark:bg-slate-900 font-medium z-10">
                      <div>
                        {row.display_name}
                        {!row.is_active && (
                          <span className="ml-1.5 text-[10px] px-1 rounded bg-red-100 text-red-700 font-semibold">NIEAKT.</span>
                        )}
                      </div>
                      <div className="text-[11px] text-slate-500">{row.org_unit_short} • {row.position || '—'}</div>
                    </td>
                    {data.systems.map((sys) => {
                      const entries = row.cells[sys.id] || [];
                      return (
                        <td key={sys.id} className="table-cell text-center p-1.5">
                          {entries.length > 0 ? (
                            <button
                              onClick={() => setSelected({ userId: row.user_id, user: row.display_name, systemId: sys.id, system: sys.name, entries })}
                              className={`w-full px-2 py-1 rounded text-[11px] font-semibold hover:opacity-80 transition ${cellColor(entries)}`}
                            >
                              {entries.length === 1 ? entries[0].role_name : `${entries.length} role`}
                            </button>
                          ) : (
                            <span className="text-slate-300 dark:text-slate-700">—</span>
                          )}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {selected && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="card max-w-xl w-full p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-lg font-bold">{selected.user}</h2>
                <p className="text-xs text-slate-500">System: {selected.system}</p>
              </div>
              <button onClick={() => setSelected(null)} className="btn-secondary text-xs">Zamknij</button>
            </div>
            <div className="space-y-3">
              {selected.entries.map((e) => (
                <div key={e.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm">{e.role_name}</span>
                    <StatusBadge status={e.status} label={e.status_display} />
                  </div>
                  <div><strong>Konto:</strong> {e.account_identifier || '—'}</div>
                  <div><strong>Nadano:</strong> {e.granted_at} | <strong>Ważne do:</strong> {e.valid_until || 'Bezterminowo'}</div>
                  <div><strong>Podstawa:</strong> {e.request_number || e.grant_basis || '—'}</div>
                  <div className="flex flex-wrap gap-2 pt-2">
                    <Link
                      to={`/requests/new?subject_user=${selected.userId}&request_type=MODIFY&system=${selected.systemId}&system_role=${e.role_id}`}
                      className="btn-secondary text-[11px] px-2.5 py-1"
                    >
                      Wniosek o zmianę
                    </Link>
                    <Link
                      to={`/requests/new?subject_user=${selected.userId}&request_type=REVOKE&system=${selected.systemId}&system_role=${e.role_id}`}
                      className="btn-primary text-[11px] px-2.5 py-1"
                    >
                      Wniosek o odebranie
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
