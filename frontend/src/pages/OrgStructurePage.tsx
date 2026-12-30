import React, { useCallback, useEffect, useState } from 'react';
import { Edit2, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { OrganizationalUnit, PaginatedResponse, UserSummary } from '../types';
import { useAuth } from '../context/AuthContext';

export const OrgStructurePage: React.FC = () => {
  const { user: me } = useAuth();
  const isAdmin = Boolean(me?.is_superadmin);
  const [items, setItems] = useState<OrganizationalUnit[]>([]);
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<OrganizationalUnit | null>(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    name: '',
    short_name: '',
    parent: '',
    manager: '',
    ad_ou_dn: '',
    is_active: true,
  });

  const load = useCallback(() => {
    setLoading(true);
    apiRequest<PaginatedResponse<OrganizationalUnit>>('/org-units/')
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
    if (isAdmin) {
      apiRequest<PaginatedResponse<UserSummary>>('/users/?is_active=true')
        .then((r) => setUsers(r.results || []))
        .catch(() => {});
    }
  }, [load, isAdmin]);

  const openCreate = () => {
    setEditing(null);
    setForm({ name: '', short_name: '', parent: '', manager: '', ad_ou_dn: '', is_active: true });
    setError('');
    setModalOpen(true);
  };

  const openEdit = (ou: OrganizationalUnit) => {
    setEditing(ou);
    setForm({
      name: ou.name,
      short_name: ou.short_name,
      parent: ou.parent || '',
      manager: ou.manager || '',
      ad_ou_dn: ou.ad_ou_dn || '',
      is_active: ou.is_active,
    });
    setError('');
    setModalOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const payload = {
      name: form.name.trim(),
      short_name: form.short_name.trim(),
      parent: form.parent || null,
      manager: form.manager || null,
      ad_ou_dn: form.ad_ou_dn.trim(),
      is_active: form.is_active,
    };
    try {
      if (editing) {
        await apiRequest(`/org-units/${editing.id}/`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/org-units/', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Błąd zapisu komórki.');
    }
  };

  const deleteUnit = async (ou: OrganizationalUnit) => {
    if (!window.confirm(`Usunąć komórkę "${ou.name}"? Operacja powiedzie się tylko, jeśli nie ma ona powiązanych wniosków.`)) {
      return;
    }
    setError('');
    try {
      await apiRequest(`/org-units/${ou.id}/`, { method: 'DELETE' });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nie udało się usunąć komórki.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Struktura organizacyjna</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Hierarchia komórek organizacyjnych z przypisaniem kierowników oraz mapowaniem OU z Active Directory.
          </p>
        </div>
        {isAdmin && (
          <button onClick={openCreate} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Dodaj komórkę
          </button>
        )}
      </div>

      {error && !modalOpen && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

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
                {isAdmin && <th className="table-head">Akcje</th>}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={isAdmin ? 8 : 7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={isAdmin ? 8 : 7} className="table-cell text-center text-slate-500">Brak komórek.</td></tr>
              ) : (
                items.map((ou) => (
                  <tr key={ou.id}>
                    <td className="table-cell font-mono font-semibold text-xs">{ou.short_name}</td>
                    <td className="table-cell font-medium">{ou.name}</td>
                    <td className="table-cell text-slate-500">{ou.parent_name || '—'}</td>
                    <td className="table-cell">{ou.manager_name || '—'}</td>
                    <td className="table-cell">{ou.members_count}</td>
                    <td className="table-cell font-mono text-[11px] text-slate-500 max-w-xs truncate">{ou.ad_ou_dn || '—'}</td>
                    <td className="table-cell">
                      <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${ou.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-200 text-slate-600'}`}>
                        {ou.is_active ? 'Aktywna' : 'Nieaktywna'}
                      </span>
                    </td>
                    {isAdmin && (
                      <td className="table-cell whitespace-nowrap">
                        <div className="flex gap-1.5">
                          <button onClick={() => openEdit(ou)} className="btn-secondary text-xs px-2 py-1" title="Edytuj">
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          <button onClick={() => deleteUnit(ou)} className="btn-secondary text-xs px-2 py-1 text-red-600 hover:text-red-700" title="Usuń">
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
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
            <h2 className="text-lg font-bold">{editing ? 'Edycja komórki' : 'Nowa komórka organizacyjna'}</h2>
            {error && <div className="p-2.5 rounded bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Nazwa komórki *</label>
                <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Skrót *</label>
                <input required className="input-field" value={form.short_name} onChange={(e) => setForm({ ...form, short_name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Komórka nadrzędna</label>
                <select className="input-field" value={form.parent} onChange={(e) => setForm({ ...form, parent: e.target.value })}>
                  <option value="">Brak (korzeń)</option>
                  {items.filter((o) => o.id !== editing?.id).map((o) => (
                    <option key={o.id} value={o.id}>{o.short_name} – {o.name}</option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Kierownik</label>
                <select className="input-field" value={form.manager} onChange={(e) => setForm({ ...form, manager: e.target.value })}>
                  <option value="">Brak</option>
                  {users.map((u) => (
                    <option key={u.id} value={u.id}>{u.full_display_name} ({u.username})</option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Mapowanie OU z Active Directory (DN)</label>
                <input className="input-field font-mono text-xs" placeholder="np. OU=JRG,OU=KP-Oswiecim,DC=kppsp,DC=local" value={form.ad_ou_dn} onChange={(e) => setForm({ ...form, ad_ou_dn: e.target.value })} />
              </div>
            </div>
            <label className="inline-flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Komórka aktywna
            </label>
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
