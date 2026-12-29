import React, { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PaginatedResponse, UserSummary } from '../types';

export const UsersPage: React.FC = () => {
  const [items, setItems] = useState<UserSummary[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    apiRequest<PaginatedResponse<UserSummary>>(`/users/?${params.toString()}`)
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, [search]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Osoby</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Katalog funkcjonariuszy i pracowników w zakresie uprawnień Twojej roli.
        </p>
      </div>

      <div className="card p-4">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj po imieniu, nazwisku, loginie lub stanowisku..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Imię i nazwisko</th>
                <th className="table-head">Login</th>
                <th className="table-head">Komórka</th>
                <th className="table-head">Stanowisko</th>
                <th className="table-head">Role w aplikacji</th>
                <th className="table-head">Status</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Brak osób.</td></tr>
              ) : (
                items.map((u) => (
                  <tr key={u.id}>
                    <td className="table-cell font-semibold">{u.full_display_name}</td>
                    <td className="table-cell font-mono text-xs">{u.username}</td>
                    <td className="table-cell">{u.org_unit_short || '—'}</td>
                    <td className="table-cell">{u.position || '—'}</td>
                    <td className="table-cell text-xs">
                      {u.role_codes.length > 0 ? u.role_codes.join(', ') : '—'}
                    </td>
                    <td className="table-cell">
                      <span
                        className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                          u.is_active
                            ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                            : 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300'
                        }`}
                      >
                        {u.is_active ? 'Aktywne' : 'Nieaktywne'}
                      </span>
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
