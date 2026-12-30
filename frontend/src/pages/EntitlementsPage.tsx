import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { History, Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { Entitlement, PaginatedResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const EntitlementsPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<Entitlement[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '');
  const [selected, setSelected] = useState<Entitlement | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('status', statusFilter);
    apiRequest<PaginatedResponse<Entitlement>>(`/entitlements/?${params.toString()}`)
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, [search, statusFilter]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Ewidencja uprawnień</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Centralny rejestr nadanych, wygasających, wymagających weryfikacji oraz odebranych dostępów.
        </p>
      </div>

      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj po osobie, systemie, roli lub podstawie..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input-field w-auto min-w-[220px]"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">Wszystkie statusy</option>
          <option value="ACTIVE">Aktywne</option>
          <option value="EXPIRING">Wygasające</option>
          <option value="EXPIRED_NOT_REVOKED">Wygasłe – nieodebrane</option>
          <option value="TO_VERIFY">Do weryfikacji</option>
          <option value="PENDING_REVOCATION">Oczekujące na odebranie</option>
          <option value="REVOKED">Odebrane</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Osoba</th>
                <th className="table-head">Komórka</th>
                <th className="table-head">System</th>
                <th className="table-head">Rola</th>
                <th className="table-head">Status</th>
                <th className="table-head">Ważne do</th>
                <th className="table-head">Podstawa</th>
                <th className="table-head">Historia</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={8} className="table-cell text-center text-slate-500">Brak wpisów w ewidencji.</td></tr>
              ) : (
                items.map((ent) => (
                  <tr key={ent.id}>
                    <td className="table-cell font-medium">
                      {ent.user_display_name}
                      {!ent.user_is_active && (
                        <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-red-100 text-red-700 font-semibold">
                          NIEAKTYWNE KONTO
                        </span>
                      )}
                    </td>
                    <td className="table-cell">{ent.org_unit_short || '—'}</td>
                    <td className="table-cell font-semibold">{ent.system_name}</td>
                    <td className="table-cell">{ent.system_role_name}</td>
                    <td className="table-cell"><StatusBadge status={ent.status} label={ent.status_display} /></td>
                    <td className="table-cell whitespace-nowrap">{ent.valid_until || 'Bezterminowo'}</td>
                    <td className="table-cell max-w-[200px] truncate text-xs text-slate-500">
                      {ent.request_number || ent.grant_basis || '—'}
                    </td>
                    <td className="table-cell">
                      <button
                        onClick={() => setSelected(ent)}
                        className="btn-secondary text-xs"
                      >
                        <History className="w-3.5 h-3.5" /> ({ent.history.length})
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="card max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-lg font-bold">
                  {selected.user_display_name} – {selected.system_name}
                </h2>
                <p className="text-xs text-slate-500">
                  Rola: {selected.system_role_name} • Konto: {selected.account_identifier || '—'}
                </p>
              </div>
              <button onClick={() => setSelected(null)} className="btn-secondary text-xs">
                Zamknij
              </button>
            </div>
            <div className="text-xs space-y-1 text-slate-600 dark:text-slate-300">
              <div><strong>Podstawa nadania:</strong> {selected.grant_basis || '—'}</div>
              <div><strong>Zatwierdzający:</strong> {selected.approved_by_name || '—'}</div>
              <div><strong>Realizujący:</strong> {selected.fulfilled_by_name || '—'}</div>
              {selected.revoked_at && (
                <div><strong>Odebrano:</strong> {selected.revoked_at} ({selected.revoke_basis})</div>
              )}
              {selected.status !== 'REVOKED' && (
                <div className="flex flex-wrap gap-2 pt-2">
                  <Link
                    to={`/requests/new?subject_user=${selected.user}&request_type=MODIFY&system=${selected.system}&system_role=${selected.system_role}`}
                    className="btn-secondary text-xs px-3 py-1.5"
                  >
                    Wniosek o zmianę
                  </Link>
                  <Link
                    to={`/requests/new?subject_user=${selected.user}&request_type=REVOKE&system=${selected.system}&system_role=${selected.system_role}`}
                    className="btn-primary text-xs px-3 py-1.5"
                  >
                    Wniosek o odebranie
                  </Link>
                </div>
              )}
            </div>
            <div className="border-t border-slate-200 dark:border-slate-800 pt-3 space-y-2">
              <div className="text-xs font-semibold uppercase text-slate-500">Historia zmian</div>
              {selected.history.map((h) => (
                <div key={h.id} className="p-2.5 rounded bg-slate-50 dark:bg-slate-800 text-xs">
                  <div className="flex justify-between font-semibold">
                    <span>{h.event_type}</span>
                    <span className="font-mono text-slate-500">
                      {new Date(h.created_at).toLocaleString('pl-PL')}
                    </span>
                  </div>
                  <div className="text-slate-600 dark:text-slate-300 mt-0.5">{h.reason}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
