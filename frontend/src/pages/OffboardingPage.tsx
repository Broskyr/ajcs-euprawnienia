import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { UserMinus } from 'lucide-react';
import { apiRequest } from '../api/client';

interface Candidate {
  id: string;
  display_name: string;
  username: string;
  org_unit_short: string;
  position: string;
  is_active: boolean;
  active_entitlements_count: number;
}

export const OffboardingPage: React.FC = () => {
  const navigate = useNavigate();
  const [items, setItems] = useState<Candidate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = () => {
    setLoading(true);
    apiRequest<Candidate[]>('/offboarding/candidates/')
      .then(setItems)
      .catch((err) => setError(err instanceof Error ? err.message : 'Brak dostępu.'))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const initiate = async (c: Candidate) => {
    if (!window.confirm(`Zainicjować zbiorcze odebranie ${c.active_entitlements_count} uprawnień dla: ${c.display_name}?`)) {
      return;
    }
    try {
      const res = await apiRequest<{ request_id: string }>(`/offboarding/${c.id}/initiate/`, {
        method: 'POST',
        body: JSON.stringify({ reason: 'Zakończenie służby / zatrudnienia (offboarding)' }),
      });
      navigate(`/requests/${res.request_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nie udało się zainicjować offboardingu.');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <UserMinus className="w-6 h-6 text-psp-red" /> Offboarding
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Zbiorcze zestawienie osób z nieodebranymi dostępami (konta nieaktywne oznaczone na górze listy).
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{error}</div>
      )}

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Osoba</th>
                <th className="table-head">Login</th>
                <th className="table-head">Komórka</th>
                <th className="table-head">Status konta</th>
                <th className="table-head">Nieodebrane dostępy</th>
                <th className="table-head">Akcja</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={6} className="table-cell text-center text-slate-500">Brak osób z aktywnymi uprawnieniami.</td></tr>
              ) : (
                items.map((c) => (
                  <tr key={c.id} className={!c.is_active ? 'bg-red-50/40 dark:bg-red-950/20' : ''}>
                    <td className="table-cell font-semibold">{c.display_name}</td>
                    <td className="table-cell font-mono text-xs">{c.username}</td>
                    <td className="table-cell">{c.org_unit_short}</td>
                    <td className="table-cell">
                      <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${c.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-red-100 text-red-800'}`}>
                        {c.is_active ? 'Aktywne' : 'Nieaktywne'}
                      </span>
                    </td>
                    <td className="table-cell font-bold">{c.active_entitlements_count}</td>
                    <td className="table-cell">
                      <button onClick={() => initiate(c)} className="btn-primary text-xs">
                        Zainicjuj odebranie
                      </button>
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
