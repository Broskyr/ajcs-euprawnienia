import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { Entitlement } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const MyEntitlementsPage: React.FC = () => {
  const [items, setItems] = useState<Entitlement[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<Entitlement[]>('/entitlements/my/')
      .then(setItems)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Moje uprawnienia</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Lista Twoich aktywnych, wygasających oraz historycznych dostępów do systemów informatycznych.
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">System</th>
                <th className="table-head">Rola / zakres</th>
                <th className="table-head">Konto</th>
                <th className="table-head">Status</th>
                <th className="table-head">Data nadania</th>
                <th className="table-head">Ważne do</th>
                <th className="table-head">Następny przegląd</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Brak przypisanych uprawnień w ewidencji.</td></tr>
              ) : (
                items.map((ent) => (
                  <tr key={ent.id}>
                    <td className="table-cell font-semibold">{ent.system_name}</td>
                    <td className="table-cell">{ent.system_role_name}</td>
                    <td className="table-cell font-mono text-xs">{ent.account_identifier || '—'}</td>
                    <td className="table-cell"><StatusBadge status={ent.status} label={ent.status_display} /></td>
                    <td className="table-cell whitespace-nowrap">{ent.granted_at}</td>
                    <td className="table-cell whitespace-nowrap">{ent.valid_until || 'Bezterminowo'}</td>
                    <td className="table-cell whitespace-nowrap">{ent.next_review_at || '—'}</td>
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
