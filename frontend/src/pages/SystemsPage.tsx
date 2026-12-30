import React, { useCallback, useEffect, useState } from 'react';
import { Edit2, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PaginatedResponse, SystemCatalog, UserSummary } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export const SystemsPage: React.FC = () => {
  const { user: me } = useAuth();
  const isAdmin = Boolean(me?.is_superadmin);
  const [items, setItems] = useState<SystemCatalog[]>([]);
  const [users, setUsers] = useState<UserSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<SystemCatalog | null>(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    code: '',
    name: '',
    category: 'System służbowy',
    description: '',
    criticality: 'MEDIUM',
    owner: '',
    review_frequency_days: 180,
    security_requirements: '',
    is_active: true,
  });

  // Inline role creation
  const [roleSys, setRoleSys] = useState<SystemCatalog | null>(null);
  const [roleForm, setRoleForm] = useState({ code: '', name: '', is_privileged: false });

  const load = useCallback(() => {
    setLoading(true);
    apiRequest<PaginatedResponse<SystemCatalog>>('/systems/')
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
    setForm({
      code: '',
      name: '',
      category: 'System służbowy',
      description: '',
      criticality: 'MEDIUM',
      owner: '',
      review_frequency_days: 180,
      security_requirements: '',
      is_active: true,
    });
    setError('');
    setModalOpen(true);
  };

  const openEdit = (s: SystemCatalog) => {
    setEditing(s);
    setForm({
      code: s.code,
      name: s.name,
      category: s.category,
      description: s.description,
      criticality: s.criticality,
      owner: s.owner || '',
      review_frequency_days: s.review_frequency_days,
      security_requirements: s.security_requirements,
      is_active: s.is_active,
    });
    setError('');
    setModalOpen(true);
  };

  const saveSystem = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const payload = {
      code: form.code.trim().toUpperCase(),
      name: form.name.trim(),
      category: form.category.trim(),
      description: form.description.trim(),
      criticality: form.criticality,
      owner: form.owner || null,
      review_frequency_days: Number(form.review_frequency_days) || 180,
      security_requirements: form.security_requirements.trim(),
      is_active: form.is_active,
    };
    try {
      if (editing) {
        await apiRequest(`/systems/${editing.id}/`, { method: 'PATCH', body: JSON.stringify(payload) });
      } else {
        await apiRequest('/systems/', { method: 'POST', body: JSON.stringify(payload) });
      }
      setModalOpen(false);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Błąd zapisu systemu.');
    }
  };

  const addRole = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!roleSys) return;
    await apiRequest('/system-roles/', {
      method: 'POST',
      body: JSON.stringify({
        system: roleSys.id,
        code: roleForm.code.trim().toUpperCase(),
        name: roleForm.name.trim(),
        is_privileged: roleForm.is_privileged,
        is_active: true,
      }),
    });
    setRoleForm({ code: '', name: '', is_privileged: false });
    setRoleSys(null);
    load();
  };

  const deleteRole = async (roleId: string) => {
    if (!window.confirm('Usunąć tę rolę systemową?')) return;
    await apiRequest(`/system-roles/${roleId}/`, { method: 'DELETE' });
    load();
  };

  const deleteSystem = async (sys: SystemCatalog) => {
    if (!window.confirm(`Usunąć system "${sys.name}"? Operacja powiedzie się tylko, jeśli nie ma on powiązanych wniosków ani wpisów w ewidencji.`)) {
      return;
    }
    setError('');
    try {
      await apiRequest(`/systems/${sys.id}/`, { method: 'DELETE' });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nie udało się usunąć systemu.');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Katalog systemów informatycznych</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Edytowalny katalog systemów, właścicieli, administratorów oraz dostępnych ról i częstotliwości przeglądów.
          </p>
        </div>
        {isAdmin && (
          <button onClick={openCreate} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Dodaj system
          </button>
        )}
      </div>

      {error && !modalOpen && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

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
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={sys.criticality} />
                  {isAdmin && (
                    <>
                      <button onClick={() => openEdit(sys)} className="btn-secondary text-xs px-2 py-1" title="Edytuj system">
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                      <button onClick={() => deleteSystem(sys)} className="btn-secondary text-xs px-2 py-1 text-red-600 hover:text-red-700" title="Usuń system">
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300">{sys.description}</p>

              <div className="grid grid-cols-2 gap-2 text-xs pt-2 border-t border-slate-100 dark:border-slate-800">
                <div><span className="text-slate-500">Właściciel:</span> <strong>{sys.owner_name || '—'}</strong></div>
                <div><span className="text-slate-500">Przegląd co:</span> <strong>{sys.review_frequency_days} dni</strong></div>
                <div><span className="text-slate-500">Administratorzy:</span> <strong>{sys.administrators_names.join(', ') || '—'}</strong></div>
                <div><span className="text-slate-500">Aktywne dostępy:</span> <strong>{sys.active_entitlements_count}</strong></div>
              </div>

              <div className="pt-2 border-t border-slate-100 dark:border-slate-800">
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-[11px] font-semibold uppercase text-slate-500">Role systemowe ({sys.roles.length})</span>
                  {isAdmin && (
                    <button onClick={() => setRoleSys(sys)} className="text-[11px] text-psp-red hover:underline flex items-center gap-0.5">
                      <Plus className="w-3 h-3" /> Dodaj rolę
                    </button>
                  )}
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {sys.roles.map((r) => (
                    <span
                      key={r.id}
                      className={`inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded border ${
                        r.is_privileged
                          ? 'bg-red-50 dark:bg-red-950/30 border-red-200 dark:border-red-800 text-red-700 dark:text-red-300'
                          : 'bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {r.name}
                      {isAdmin && (
                        <button onClick={() => deleteRole(r.id)} className="opacity-60 hover:opacity-100" title="Usuń rolę">
                          <Trash2 className="w-3 h-3" />
                        </button>
                      )}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={saveSystem} className="card max-w-lg w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">{editing ? 'Edycja systemu' : 'Nowy system informatyczny'}</h2>
            {error && <div className="p-2.5 rounded bg-red-50 border border-red-200 text-xs text-red-700">{error}</div>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Kod systemu *</label>
                <input required className="input-field font-mono" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Nazwa *</label>
                <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Kategoria</label>
                <input className="input-field" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Krytyczność</label>
                <select className="input-field" value={form.criticality} onChange={(e) => setForm({ ...form, criticality: e.target.value })}>
                  <option value="LOW">Niska</option>
                  <option value="MEDIUM">Średnia</option>
                  <option value="HIGH">Wysoka</option>
                  <option value="CRITICAL">Krytyczna</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Właściciel biznesowy</label>
                <select className="input-field" value={form.owner} onChange={(e) => setForm({ ...form, owner: e.target.value })}>
                  <option value="">Brak</option>
                  {users.map((u) => <option key={u.id} value={u.id}>{u.full_display_name}</option>)}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Przegląd co (dni)</label>
                <input type="number" min={1} className="input-field" value={form.review_frequency_days} onChange={(e) => setForm({ ...form, review_frequency_days: Number(e.target.value) })} />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Opis</label>
                <textarea rows={2} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold mb-1">Wymagania bezpieczeństwa</label>
                <input className="input-field" value={form.security_requirements} onChange={(e) => setForm({ ...form, security_requirements: e.target.value })} />
              </div>
            </div>
            <label className="inline-flex items-center gap-2 text-sm">
              <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
              System aktywny
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Zapisz</button>
            </div>
          </form>
        </div>
      )}

      {roleSys && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={addRole} className="card max-w-md w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">Nowa rola dla: {roleSys.name}</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">Kod roli *</label>
              <input required className="input-field font-mono" value={roleForm.code} onChange={(e) => setRoleForm({ ...roleForm, code: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Nazwa roli *</label>
              <input required className="input-field" value={roleForm.name} onChange={(e) => setRoleForm({ ...roleForm, name: e.target.value })} />
            </div>
            <label className="inline-flex items-center gap-2 text-sm">
              <input type="checkbox" checked={roleForm.is_privileged} onChange={(e) => setRoleForm({ ...roleForm, is_privileged: e.target.checked })} />
              Rola uprzywilejowana / administracyjna
            </label>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setRoleSys(null)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Dodaj rolę</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
