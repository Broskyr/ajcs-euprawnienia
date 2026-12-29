import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { OrganizationalUnit, PaginatedResponse } from '../types';

export const OrgStructurePage: React.FC = () => {
  const [items, setItems] = useState<OrganizationalUnit[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<PaginatedResponse<OrganizationalUnit>>('/org-units/')
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Struktura organizacyjna</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Hierarchia komórek organizacyjnych z przypisaniem kierowników oraz mapowaniem OU z Active Directory.
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Skrót</th>
                <th className="table-head">Nazwa komórki</th>
                <th className="table-head">Komórka nadrzędna</th>
                <th className="table-head">Kierownik</th>
                <th className="table-head">Pracownicy</th>
                <th className="table-head">Mapowanie OU (AD)</th>
                <th className="table-head">Status</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Brak komórek.</td></tr>
              ) : (
                items.map((ou) => (
                  <tr key={ou.id}>
                    <td className="table-cell font-mono font-semibold text-xs">{ou.short_name}</td>
                    <td className="table-cell font-medium">{ou.name}</td>
                    <td className="table-cell text-slate-500">{ou.parent_name || '—'}</td>
                    <td className="table-cell">{ou.manager_name || '—'}</td>
                    <td className="table-cell">{ou.members_count}</td>
                    <td className="table-cell font-mono text-[11px] text-slate-500 max-w-xs truncate">
                      {ou.ad_ou_dn || '—'}
                    </td>
                    <td className="table-cell">
                      <span
                        className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${
                          ou.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'
                        }`}
                      >
                        {ou.is_active ? 'Aktywna' : 'Nieaktywna'}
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
