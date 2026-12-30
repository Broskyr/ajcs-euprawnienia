import React, { useEffect, useState } from 'react';
import { CheckCircle2, ClipboardCheck, Plus } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PaginatedResponse, SystemCatalog } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

interface ReviewItem {
  id: string;
  system_name: string;
  owner_name: string;
  title: string;
  due_date: string;
  status: string;
  status_display: string;
  total_entitlements: number;
  decided_count: number;
}

interface ReviewEnt {
  id: string;
  user_display_name: string;
  user_is_active: boolean;
  org_unit_short: string;
  system_role_name: string;
  status: string;
  status_display: string;
  granted_at: string;
  decision: { decision: string; decision_display: string; linked_request_number: string } | null;
}

export const ReviewsPage: React.FC = () => {
  const { user, hasRole } = useAuth();
  const canCreate = Boolean(user?.is_superadmin || hasRole('SYSTEM_OWNER'));
  const [reviews, setReviews] = useState<ReviewItem[]>([]);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [activeReview, setActiveReview] = useState<ReviewItem | null>(null);
  const [ents, setEnts] = useState<ReviewEnt[]>([]);
  const [msg, setMsg] = useState('');
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ system: '', title: '', due_date: '' });

  const loadReviews = () => {
    apiRequest<ReviewItem[]>('/reviews/').then(setReviews).catch(() => {});
  };

  useEffect(() => {
    loadReviews();
    if (canCreate) {
      apiRequest<PaginatedResponse<SystemCatalog>>('/systems/?is_active=true')
        .then((r) => setSystems(r.results || []))
        .catch(() => {});
    }
  }, [canCreate]);

  const createReview = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/reviews/', {
      method: 'POST',
      body: JSON.stringify({ system: form.system, title: form.title.trim(), due_date: form.due_date }),
    });
    setForm({ system: '', title: '', due_date: '' });
    setCreateOpen(false);
    loadReviews();
  };

  const openReview = async (rev: ReviewItem) => {
    setActiveReview(rev);
    setMsg('');
    const list = await apiRequest<ReviewEnt[]>(`/reviews/${rev.id}/entitlements/`);
    setEnts(list);
  };

  const decide = async (entId: string, decision: string) => {
    if (!activeReview) return;
    const res = await apiRequest<{ decision_display: string; linked_request_number: string }>(
      `/reviews/${activeReview.id}/decide/`,
      { method: 'POST', body: JSON.stringify({ entitlement: entId, decision, comment: 'Decyzja z panelu przeglądu' }) }
    );
    setMsg(
      res.linked_request_number
        ? `Zapisano decyzję: ${res.decision_display} (utworzono wniosek ${res.linked_request_number}).`
        : `Zapisano decyzję: ${res.decision_display}.`
    );
    await openReview(activeReview);
    loadReviews();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2">
            <ClipboardCheck className="w-6 h-6 text-psp-red" /> Okresowe przeglądy uprawnień
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Recertyfikacja dostępów przez właścicieli systemów. Skierowanie do odebrania automatycznie tworzy wniosek.
          </p>
        </div>
        {canCreate && (
          <button onClick={() => setCreateOpen(true)} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Nowy przegląd
          </button>
        )}
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" /> {msg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {reviews.map((r) => (
          <div key={r.id} className="card p-5 space-y-3">
            <div className="flex items-start justify-between gap-2">
              <div className="font-bold text-sm">{r.title || r.system_name}</div>
              <StatusBadge status={r.status === 'OPEN' ? 'PENDING_APPROVAL' : 'COMPLETED'} label={r.status_display} />
            </div>
            <div className="text-xs text-slate-500 space-y-1">
              <div>System: <strong>{r.system_name}</strong></div>
              <div>Właściciel: <strong>{r.owner_name || '—'}</strong></div>
              <div>Termin: <strong>{r.due_date}</strong></div>
              <div>Postęp: <strong>{r.decided_count} / {r.total_entitlements}</strong></div>
            </div>
            <button onClick={() => openReview(r)} className="btn-navy text-xs w-full">
              Otwórz listę dostępów
            </button>
          </div>
        ))}
      </div>

      {activeReview && (
        <div className="card overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
            <span className="font-semibold text-sm">Dostępy do weryfikacji: {activeReview.system_name}</span>
            <button onClick={() => setActiveReview(null)} className="btn-secondary text-xs">Zamknij</button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="table-head">Osoba</th>
                  <th className="table-head">Komórka</th>
                  <th className="table-head">Rola</th>
                  <th className="table-head">Status</th>
                  <th className="table-head">Decyzja</th>
                </tr>
              </thead>
              <tbody>
                {ents.map((e) => (
                  <tr key={e.id}>
                    <td className="table-cell font-medium">
                      {e.user_display_name}
                      {!e.user_is_active && <span className="ml-1.5 text-[10px] px-1 rounded bg-red-100 text-red-700">NIEAKT.</span>}
                    </td>
                    <td className="table-cell">{e.org_unit_short}</td>
                    <td className="table-cell">{e.system_role_name}</td>
                    <td className="table-cell"><StatusBadge status={e.status} label={e.status_display} /></td>
                    <td className="table-cell">
                      {e.decision ? (
                        <span className="text-xs font-semibold text-emerald-700">
                          {e.decision.decision_display}
                          {e.decision.linked_request_number ? ` (${e.decision.linked_request_number})` : ''}
                        </span>
                      ) : (
                        <div className="flex flex-wrap gap-1.5">
                          <button onClick={() => decide(e.id, 'CONFIRM')} className="btn-navy text-[11px] px-2.5 py-1">Potwierdź</button>
                          <button onClick={() => decide(e.id, 'EXTRA_VERIFY')} className="btn-secondary text-[11px] px-2.5 py-1">Weryfikuj</button>
                          <button onClick={() => decide(e.id, 'REVOKE')} className="btn-primary text-[11px] px-2.5 py-1">Odbierz</button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {createOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={createReview} className="card max-w-md w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">Uruchom nowy przegląd uprawnień</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">System *</label>
              <select required className="input-field" value={form.system} onChange={(e) => setForm({ ...form, system: e.target.value })}>
                <option value="">Wybierz system...</option>
                {systems.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Nazwa / tytuł przeglądu</label>
              <input className="input-field" placeholder="np. Przegląd półroczny EZD" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Termin zakończenia *</label>
              <input required type="date" className="input-field" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setCreateOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Utwórz przegląd</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
