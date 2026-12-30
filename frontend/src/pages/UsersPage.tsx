import React, { useCallback, useEffect, useState } from 'react';
import { Edit2, Plus, Search, Shield, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { OrganizationalUnit, PaginatedResponse, SystemCatalog, UserSummary } from '../types';
import { useAuth } from '../context/AuthContext';

interface RoleDef {
  id: string;
  code: string;
  name: string;
}

interface RoleAssignmentItem {
  id: string;
  role_code: string;
  role_name: string;
  org_unit_short?: string;
  org_unit_name: string | null;
  system_name: string | null;
}

export const UsersPage: React.FC = () => {
  const { user: me } = useAuth();
  const isAdmin = Boolean(me?.is_superadmin);
  const [items, setItems] = useState<UserSummary[]>([]);
  const [orgUnits, setOrgUnits] = useState<OrganizationalUnit[]>([]);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [roles, setRoles] = useState<RoleDef[]>([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  // Create / Edit modal
  const [editing, setEditing] = useState<UserSummary | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    username: '',
    first_name: '',
    last_name: '',
    email: '',
    position: '',
    org_unit: '',
    is_active: true,
    password: '',
  });

  // Role management modal
  const [roleUser, setRoleUser] = useState<UserSummary | null>(null);
  const [assignments, setAssignments] = useState<RoleAssignmentItem[]>([]);
  const [newAssign, setNewAssign] = useState({ role: '', org_unit: '', system: '' });

  const load = useCallback(() => {
    setLoading(true);
    const params = new URLSearchParams();
    if (search.trim()) params.set('search', search.trim());
    apiRequest<PaginatedResponse<UserSummary>>(`/users/?${params.toString()}`)
      .then((res) => {
        const list = [...(res.results || [])].sort((a, b) => {
          const aEmpty = !a.last_name?.trim();
          const bEmpty = !b.last_name?.trim();
          if (aEmpty !== bEmpty) return aEmpty ? 1 : -1;
          const byLast = (a.last_name || '').localeCompare(b.last_name || '', 'pl', { sensitivity: 'base' });
          if (byLast !== 0) return byLast;
          const byFirst = (a.first_name || '').localeCompare(b.first_name || '', 'pl', { sensitivity: 'base' });
          if (byFirst !== 0) return byFirst;
          return (a.username || '').localeCompare(b.username || '', 'pl', { sensitivity: 'base' });
        });
        setItems(list);
      })
      .finally(() => setLoading(false));
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!isAdmin) return;
    apiRequest<PaginatedResponse<OrganizationalUnit>>('/org-units/').then((r) => setOrgUnits(r.results || [])).catch(() => {});
    apiRequest<PaginatedResponse<SystemCatalog>>('/systems/').then((r) => setSystems(r.results || [])).catch(() => {});
    apiRequest<RoleDef[]>('/roles/').then(setRoles).catch(() => {});
  }, [isAdmin]);

  const openCreate = () => {
    setEditing(null);
    setForm({ username: '', first_name: '', last_name: '', email: '', position: '', org_unit: '', is_active: true, password: '' });
    setError('');
    setModalOpen(true);
  };

  const openEdit = (u: UserSummary) => {
    setEditing(u);
    setForm({
      username: u.username,
      first_name: u.first_name,
      last_name: u.last_name,
      email: u.email,
      position: u.position,
      org_unit: u.org_unit || '',
      is_active: u.is_active,
      password: '',
    });
    setError('');
    setModalOpen(true);
  };

  const saveUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const payload: Record<string, unknown> = {
      username: form.username.trim(),
      first_name: form.first_name.trim(),
      last_name: form.last_name.trim(),
      display_name: `${form.first_name.trim()} ${form.last_name.trim()}`.trim() || form.username.trim(),
      email: form.email.trim(),
      position: form.position.trim(),
      org_unit: form.org_unit || null,
      is_active: form.is_active,
    };
    if (!editing && form.password.trim()) {
      payload.password = form.password.trim();
    }
    try {
      if (editing) {
        await apiRequest(`/users/${editing.id}/`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/users/', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Błąd zapisu użytkownika.');
    }
  };

  const openRoles = async (u: UserSummary) => {
    setRoleUser(u);
    setNewAssign({ role: '', org_unit: '', system: '' });
    const res = await apiRequest<PaginatedResponse<RoleAssignmentItem>>(`/role-assignments/?user=${u.id}`);
    setAssignments(res.results || []);
  };

  const addRole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!roleUser || !newAssign.role) return;
    await apiRequest('/role-assignments/', {
      method: 'POST',
      body: JSON.stringify({
        user: roleUser.id,
        role: newAssign.role,
        org_unit: newAssign.org_unit || null,
        system: newAssign.system || null,
        is_active: true,
      }),
    });
    await openRoles(roleUser);
    load();
  };

  const removeRole = async (assignId: string) => {
    if (!roleUser) return;
    await apiRequest(`/role-assignments/${assignId}/`, { method: 'DELETE' });
    await openRoles(roleUser);
    load();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Osoby</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Katalog funkcjonariuszy i pracowników w zakresie uprawnień Twojej roli.
          </p>
        </div>
        {isAdmin && (
          <button onClick={openCreate} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Dodaj osobę
          </button>
        )}
      </div>

      <div className="card p-4">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            className="input-field pl-9"
            placeholder="Szukaj po imieniu, nazwisku, loginie lub stanowisku..."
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
                <th className="table-head">Imię i nazwisko</th>
                <th className="table-head">Login</th>
                <th className="table-head">Komórka</th>
                <th className="table-head">Stanowisko</th>
                <th className="table-head">Role w aplikacji</th>
                <th className="table-head">Status</th>
                {isAdmin && <th className="table-head">Akcje</th>}
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={isAdmin ? 7 : 6} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={isAdmin ? 7 : 6} className="table-cell text-center text-slate-500">Brak osób.</td></tr>
              ) : (
                items.map((u) => (
                  <tr key={u.id}>
                    <td className="table-cell font-semibold">{u.full_display_name}</td>
                    <td className="table-cell font-mono text-xs">{u.username}</td>
                    <td className="table-cell">{u.org_unit_short || '—'}</td>
                    <td className="table-cell">{u.position || '—'}</td>
                    <td className="table-cell text-xs">{u.role_codes.length > 0 ? u.role_codes.join(', ') : '—'}</td>
                    <td className="table-cell">
                      <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium ${u.is_active ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300' : 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300'}`}>
                        {u.is_active ? 'Aktywne' : 'Nieaktywne'}
                      </span>
                    </td>
                    {isAdmin && (
                      <td className="table-cell whitespace-nowrap">
                        <div className="flex gap-1.5">
                          <button onClick={() => openEdit(u)} className="btn-secondary text-xs px-2 py-1" title="Edytuj">
                            <Edit2 className="w-3.5 h-3.5" />
                          </button>
                          <button onClick={() => openRoles(u)} className="btn-navy text-xs px-2 py-1" title="Role RBAC">
                            <Shield className="w-3.5 h-3.5" /> Role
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
          <form onSubmit={saveUser} className="card max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">{editing ? 'Edycja osoby' : 'Nowa osoba'}</h2>
            {error && <div className="p-2.5 rounded bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Login *</label>
                <input required disabled={Boolean(editing)} className="input-field" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">E-mail</label>
                <input type="email" className="input-field" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Imię</label>
                <input className="input-field" value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Nazwisko</label>
                <input className="input-field" value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Stanowisko</label>
                <input className="input-field" value={form.position} onChange={(e) => setForm({ ...form, position: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Komórka organizacyjna</label>
                <select className="input-field" value={form.org_unit} onChange={(e) => setForm({ ...form, org_unit: e.target.value })}>
                  <option value="">Brak</option>
                  {orgUnits.map((ou) => (
                    <option key={ou.id} value={ou.id}>{ou.short_name} – {ou.name}</option>
                  ))}
                </select>
              </div>
            </div>
            {!editing && (
              <div>
                <label className="block text-xs font-semibold mb-1">Hasło lokalne (opcjonalnie; puste dla kont AD)</label>
                <input type="password" className="input-field" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
              </div>
            )}
            <label className="inline-flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              Konto aktywne
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Zapisz</button>
            </div>
          </form>
        </div>
      )}

      {roleUser && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="card max-w-xl w-full p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold">Role RBAC: {roleUser.full_display_name}</h2>
              <button onClick={() => setRoleUser(null)} className="btn-secondary text-xs">Zamknij</button>
            </div>
            <div className="space-y-2 max-h-56 overflow-y-auto">
              {assignments.length === 0 ? (
                <div className="text-xs text-slate-500">Brak przypisanych ról.</div>
              ) : (
                assignments.map((a) => (
                  <div key={a.id} className="flex items-center justify-between p-2.5 rounded border border-slate-200 dark:border-slate-700 text-xs">
                    <div>
                      <strong>{a.role_name}</strong>
                      {a.org_unit_name && <span className="text-slate-500"> • komórka: {a.org_unit_name}</span>}
                      {a.system_name && <span className="text-slate-500"> • system: {a.system_name}</span>}
                    </div>
                    <button onClick={() => removeRole(a.id)} className="text-red-600 hover:underline flex items-center gap-1">
                      <Trash2 className="w-3.5 h-3.5" /> Usuń
                    </button>
                  </div>
                ))
              )}
            </div>
            <form onSubmit={addRole} className="pt-3 border-t border-slate-200 dark:border-slate-800 grid grid-cols-1 sm:grid-cols-3 gap-2">
              <select required className="input-field" value={newAssign.role} onChange={(e) => setNewAssign({ ...newAssign, role: e.target.value })}>
                <option value="">Wybierz rolę...</option>
                {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
              <select className="input-field" value={newAssign.org_unit} onChange={(e) => setNewAssign({ ...newAssign, org_unit: e.target.value })}>
                <option value="">Komórka (opcjonalnie)</option>
                {orgUnits.map((ou) => <option key={ou.id} value={ou.id}>{ou.short_name}</option>)}
              </select>
              <select className="input-field" value={newAssign.system} onChange={(e) => setNewAssign({ ...newAssign, system: e.target.value })}>
                <option value="">System (opcjonalnie)</option>
                {systems.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
              <button type="submit" className="btn-primary text-xs sm:col-span-3">Przypisz rolę</button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
