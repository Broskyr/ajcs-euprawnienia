import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { PaginatedResponse, SystemCatalog } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const SystemsPage: React.FC = () => {
  const [items, setItems] = useState<SystemCatalog[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<PaginatedResponse<SystemCatalog>>('/systems/')
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Katalog systemów informatycznych</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Edytowalny katalog systemów, właścicieli, administratorów oraz dostępnych ról i częstotliwości przeglądów.
        </p>
      </div>

      {loading ? (
        <div className="text-sm text-slate-500 py-8">Ładowanie katalogu systemów...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {items.map((sys) => (
            <div key={sys.id} className="card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="font-bold text-base">
                    {sys.name} <span className="text-xs font-mono text-slate-400">({sys.code})</span>
                  </div>
                  <div className="text-xs text-slate-500">{sys.category}</div>
                </div>
                <StatusBadge status={sys.criticality} />
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300">{sys.description}</p>

              <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-slate-100 dark:border-slate-800">
                <div>
                  <span className="text-slate-500">Właściciel:</span>{' '}
                  <strong>{sys.owner_name || '—'}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Przegląd co:</span>{' '}
                  <strong>{sys.review_frequency_days} dni</strong>
                </div>
                <div>
                  <span className="text-slate-500">Administratorzy:</span>{' '}
                  <strong>{sys.administrators_names.join(', ') || '—'}</strong>
                </div>
                <div>
                  <span className="text-slate-500">Aktywne dostępy:</span>{' '}
                  <strong>{sys.active_entitlements_count}</strong>
                </div>
              </div>

              <div className="pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="text-[11px] font-semibold uppercase text-slate-500 mb-1.5">
                  Role systemowe ({sys.roles.length})
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {sys.roles.map((r) => (
                    <span
                      key={r.id}
                      className={`text-xs px-2 py-0.5 rounded border ${
                        r.is_privileged
                          ? 'bg-red-50 dark:bg-red-950/30 border-red-200 dark:border-red-800 text-red-700 dark:text-red-300'
                          : 'bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {r.name}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
