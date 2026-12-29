import React, { useEffect, useState } from 'react';
import { CheckCircle2, Search, ShieldAlert, ShieldCheck } from 'lucide-react';
import { apiRequest } from '../api/client';
import { AuditEvent, PaginatedResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const AuditLogPage: React.FC = () => {
  const [items, setItems] = useState<AuditEvent[]>([]);
  const [search, setSearch] = useState('');
  const [integrity, setIntegrity] = useState<{ valid: boolean; checked_count: number; reason: string } | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    apiRequest<PaginatedResponse<AuditEvent>>(`/audit-events/?${params.toString()}`)
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, [search]);

  const verifyChain = async () => {
    const res = await apiRequest<{ valid: boolean; checked_count: number; reason: string }>(
      '/audit-events/verify/'
    );
    setIntegrity(res);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Dziennik audytowy</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Niezmienny rejestr zdarzeń bezpieczeństwa z łańcuchem skrótów SHA-256.
          </p>
        </div>
        <button onClick={verifyChain} className="btn-navy text-xs">
          <ShieldCheck className="w-4 h-4" /> Weryfikuj integralność łańcucha
        </button>
      </div>

      {integrity && (
        <div
          className={`p-3 rounded-lg text-sm border flex items-center gap-2 ${
            integrity.valid
              ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/30 dark:border-emerald-800 dark:text-emerald-300'
              : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/30 dark:border-red-800 dark:text-red-300'
          }`}
        >
          {integrity.valid ? <CheckCircle2 className="w-4 h-4" /> : <ShieldAlert className="w-4 h-4" />}
          <span>
            {integrity.reason} (sprawdzono rekordów: <strong>{integrity.checked_count}</strong>)
          </span>
        </div>
      )}

      <div className="card p-4">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj po akcji, aktorze, obiekcie lub correlation ID..."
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
                <th className="table-head">Data i czas</th>
                <th className="table-head">Akcja</th>
                <th className="table-head">Aktor</th>
                <th className="table-head">Obiekt</th>
                <th className="table-head">Wynik</th>
                <th className="table-head">IP</th>
                <th className="table-head">Skrót SHA-256</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Brak zdarzeń.</td></tr>
              ) : (
                items.map((ev) => (
                  <tr key={ev.id}>
                    <td className="table-cell whitespace-nowrap text-xs text-slate-500">
                      {new Date(ev.created_at).toLocaleString('pl-PL')}
                    </td>
                    <td className="table-cell font-mono text-xs font-semibold">{ev.action}</td>
                    <td className="table-cell">{ev.actor_username || 'system'}</td>
                    <td className="table-cell text-xs">{ev.object_type}</td>
                    <td className="table-cell"><StatusBadge status={ev.result} /></td>
                    <td className="table-cell font-mono text-xs text-slate-500">{ev.ip_address || '—'}</td>
                    <td className="table-cell font-mono text-[11px] text-slate-500">
                      {ev.entry_hash.slice(0, 12)}…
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
