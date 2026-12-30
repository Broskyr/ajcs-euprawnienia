import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

interface Substitution {
  id: string;
  principal_name: string;
  deputy_name: string;
  scope_type_display: string;
  org_unit_short: string | null;
  system_name: string | null;
  start_date: string;
  end_date: string;
  reason: string;
  is_active: boolean;
}

export const SubstitutionsPage: React.FC = () => {
  const [items, setItems] = useState<Substitution[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<Substitution[]>('/substitutions/')
      .then(setItems)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Zastępstwa</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Czasowe zastępstwa kierowników komórek i właścicieli systemów. Każda decyzja zastępcy jest odnotowywana w audycie.
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Osoba zastępowana</th>
                <th className="table-head">Zastępca</th>
                <th className="table-head">Zakres</th>
                <th className="table-head">Komórka / System</th>
                <th className="table-head">Okres</th>
                <th className="table-head">Powód</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Brak zdefiniowanych zastępstw.</td></tr>
              ) : (
                items.map((s) => (
                  <tr key={s.id}>
                    <td className="table-cell font-medium">{s.principal_name}</td>
                    <td className="table-cell font-semibold">{s.deputy_name}</td>
                    <td className="table-cell text-xs">{s.scope_type_display}</td>
                    <td className="table-cell">{s.system_name || s.org_unit_short || '—'}</td>
                    <td className="table-cell whitespace-nowrap text-xs">{s.start_date} – {s.end_date}</td>
                    <td className="table-cell text-xs text-slate-500">{s.reason || '—'}</td>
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
