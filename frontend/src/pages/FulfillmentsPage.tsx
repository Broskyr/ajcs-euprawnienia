import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Wrench } from 'lucide-react';
import { apiRequest } from '../api/client';
import { RequestItem } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const FulfillmentsPage: React.FC = () => {
  const [items, setItems] = useState<RequestItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<RequestItem[]>('/request-items/pending-fulfillments/')
      .then(setItems)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold flex items-center gap-2">
          <Wrench className="w-6 h-6 text-psp-red" /> Zadania do realizacji
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Zatwierdzone pozycje wniosków przekazane do realizacji przez administratorów systemów.
        </p>
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Wniosek</th>
                <th className="table-head">Osoba</th>
                <th className="table-head">System</th>
                <th className="table-head">Rola</th>
                <th className="table-head">Operacja</th>
                <th className="table-head">Status</th>
                <th className="table-head">Akcja</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Brak zatwierdzonych zadań do realizacji.</td></tr>
              ) : (
                items.map((it) => (
                  <tr key={it.id}>
                    <td className="table-cell font-semibold">{it.request_number}</td>
                    <td className="table-cell">{it.subject_user_name}</td>
                    <td className="table-cell font-medium">{it.system_name}</td>
                    <td className="table-cell">{it.system_role_name}</td>
                    <td className="table-cell">{it.operation_type_display}</td>
                    <td className="table-cell"><StatusBadge status={it.status} label={it.status_display} /></td>
                    <td className="table-cell">
                      <Link to={`/requests/${it.request}`} className="btn-primary text-xs">
                        Realizuj <ArrowRight className="w-3.5 h-3.5" />
                      </Link>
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
