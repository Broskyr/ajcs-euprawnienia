import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { OrganizationalUnit, PaginatedResponse, SystemCatalog, UserSummary } from '../types';
import { useAuth } from '../context/AuthContext';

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
  const { user: me } = useAuth();
  const isAdmin = Boolean(me?.is_superadmin);
  const [items, setItems] = useState<Substitution[]>([]);
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [orgUnits, setOrgUnits] = useState<OrganizationalUnit[]>([]);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    principal: '',
    deputy: '',
    scope_type: 'ORG_MANAGER',
    org_unit: '',
    system: '',
    start_date: '',
    end_date: '',
    reason: '',
  });

  const load = useCallback(() => {
    setLoading(true);
    apiRequest<Substitution[]>('/substitutions/')
      .then(setItems)
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
    if (isAdmin) {
      apiRequest<PaginatedResponse<UserSummary>>('/users/?is_active=true').then((r) => setUsers(r.results || [])).catch(() => {});
      apiRequest<PaginatedResponse<OrganizationalUnit>>('/org-units/').then((r) => setOrgUnits(r.results || [])).catch(() => {});
      apiRequest<PaginatedResponse<SystemCatalog>>('/systems/').then((r) => setSystems(r.results || [])).catch(() => {});
    }
  }, [load, isAdmin]);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/substitutions/', {
      method: 'POST',
      body: JSON.stringify({
        principal: form.principal,
        deputy: form.deputy,
        scope_type: form.scope_type,
        org_unit: form.scope_type === 'ORG_MANAGER' ? form.org_unit || null : null,
        system: form.scope_type === 'SYSTEM_OWNER' ? form.system || null : null,
        start_date: form.start_date,
        end_date: form.end_date,
        reason: form.reason.trim(),
        is_active: true,
      }),
    });
    setModalOpen(false);
    load();
  };

  const remove = async (id: string) => {
    if (!window.confirm('Usunąć to zastępstwo?')) return;
    await apiRequest(`/substitutions/${id}/`, { method: 'DELETE' });
    load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Zastępstwa</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Czasowe zastępstwa kierowników komórek i właścicieli systemów. Każda decyzja zastępcy jest odnotowywana w audycie.
          </p>
        </div>
        {isAdmin && (
          <button onClick={() => setModalOpen(true)} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Dodaj zastępstwo
          </button>
        )}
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
                {isAdmin && <th className="table-head">Akcje</th>}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={isAdmin ? 7 : 6} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={isAdmin ? 7 : 6} className="table-cell text-center text-slate-500">Brak zdefiniowanych zastępstw.</td></tr>
              ) : (
                items.map((s) => (
                  <tr key={s.id}>
                    <td className="table-cell font-medium">{s.principal_name}</td>
                    <td className="table-cell font-semibold">{s.deputy_name}</td>
                    <td className="table-cell text-xs">{s.scope_type_display}</td>
                    <td className="table-cell">{s.system_name || s.org_unit_short || '—'}</td>
                    <td className="table-cell whitespace-nowrap text-xs">{s.start_date} – {s.end_date}</td>
                    <td className="table-cell text-xs text-slate-500">{s.reason || '—'}</td>
                    {isAdmin && (
                      <td className="table-cell">
                        <button onClick={() => remove(s.id)} className="text-red-600 hover:underline text-xs flex items-center gap-1">
                          <Trash2 className="w-3.5 h-3.5" /> Usuń
                        </button>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={save} className="card max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">Nowe zastępstwo</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Osoba zastępowana *</label>
                <select required className="input-field" value={form.principal} onChange={(e) => setForm({ ...form, principal: e.target.value })}>
                  <option value="">Wybierz...</option>
                  {users.map((u) => <option key={u.id} value={u.id}>{u.full_display_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Zastępca *</label>
                <select required className="input-field" value={form.deputy} onChange={(e) => setForm({ ...form, deputy: e.target.value })}>
                  <option value="">Wybierz...</option>
                  {users.map((u) => <option key={u.id} value={u.id}>{u.full_display_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Zakres *</label>
                <select className="input-field" value={form.scope_type} onChange={(e) => setForm({ ...form, scope_type: e.target.value })}>
                  <option value="ORG_MANAGER">Kierownik komórki</option>
                  <option value="SYSTEM_OWNER">Właściciel systemu</option>
                </select>
              </div>
              <div>
                {form.scope_type === 'ORG_MANAGER' ? (
                  <>
                    <label className="block text-xs font-semibold mb-1">Komórka</label>
                    <select className="input-field" value={form.org_unit} onChange={(e) => setForm({ ...form, org_unit: e.target.value })}>
                      <option value="">Wszystkie</option>
                      {orgUnits.map((ou) => <option key={ou.id} value={ou.id}>{ou.short_name} – {ou.name}</option>)}
                    </select>
                  </>
                ) : (
                  <>
                    <label className="block text-xs font-semibold mb-1">System</label>
                    <select className="input-field" value={form.system} onChange={(e) => setForm({ ...form, system: e.target.value })}>
                      <option value="">Wszystkie</option>
                      {systems.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </select>
                  </>
                )}
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Data rozpoczęcia *</label>
                <input required type="date" className="input-field" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Data zakończenia *</label>
                <input required type="date" className="input-field" value={form.end_date} onChange={(e) => setForm({ ...form, end_date: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Powód zastępstwa</label>
                <input className="input-field" value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Zapisz</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
