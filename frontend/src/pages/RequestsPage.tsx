import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { AccessRequest, PaginatedResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export const RequestsPage: React.FC = () => {
  const { user, hasRole } = useAuth();
  const [items, setItems] = useState<AccessRequest[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const canCreate = Boolean(
    user?.is_superadmin || hasRole('ORG_MANAGER') || (user?.managed_org_unit_ids?.length ?? 0) > 0
  );

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    if (statusFilter) params.set('aggregate_status', statusFilter);
    apiRequest<PaginatedResponse<AccessRequest>>(`/requests/?${params.toString()}`)
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, [search, statusFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Wnioski o uprawnienia</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Elektroniczny obieg wniosków wielopozycyjnych z wersjonowaniem i automatycznym PDF.
          </p>
        </div>
        {canCreate && (
          <Link to="/requests/new" className="btn-primary">
            <Plus className="w-4 h-4" />
            Nowy wniosek
          </Link>
        )}
      </div>

      <div className="card p-4 flex flex-wrap gap-3 items-center">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj po numerze wniosku, osobie lub uzasadnieniu..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input-field w-auto min-w-[200px]"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">Wszystkie statusy</option>
          <option value="DRAFT">Roboczy</option>
          <option value="PENDING_APPROVAL">Oczekuje na akceptację</option>
          <option value="RETURNED">Zwrócony do poprawy</option>
          <option value="IN_FULFILLMENT">W realizacji</option>
          <option value="PARTIALLY_COMPLETED">Zakończony częściowo</option>
          <option value="COMPLETED">Zakończony</option>
          <option value="REJECTED">Odrzucony</option>
        </select>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Numer</th>
                <th className="table-head">Typ</th>
                <th className="table-head">Osoba objęta</th>
                <th className="table-head">Komórka</th>
                <th className="table-head">Pozycje</th>
                <th className="table-head">Wersja</th>
                <th className="table-head">Status</th>
                <th className="table-head">Utworzono</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={8} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={8} className="table-cell text-center text-slate-500">Brak wniosków.</td></tr>
              ) : (
                items.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="table-cell">
                      <Link to={`/requests/${r.id}`} className="font-semibold text-psp-red hover:underline">
                        {r.request_number}
                      </Link>
                    </td>
                    <td className="table-cell">{r.request_type_display}</td>
                    <td className="table-cell font-medium">{r.subject_user_name}</td>
                    <td className="table-cell">{r.org_unit_short}</td>
                    <td className="table-cell">{r.items_count}</td>
                    <td className="table-cell">v{r.current_version}</td>
                    <td className="table-cell">
                      <StatusBadge status={r.aggregate_status} label={r.aggregate_status_display} />
                    </td>
                    <td className="table-cell whitespace-nowrap text-xs text-slate-500">
                      {new Date(r.created_at).toLocaleString('pl-PL')}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
