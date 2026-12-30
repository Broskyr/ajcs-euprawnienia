import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PaginatedResponse, SystemCatalog } from '../types';
import { useAuth } from '../context/AuthContext';

interface ProfileItem {
  id: string;
  system: string;
  system_name: string;
  system_code: string;
  system_role: string;
  system_role_name: string;
  is_privileged: boolean;
}

interface JobProfile {
  id: string;
  name: string;
  description: string;
  items: ProfileItem[];
}

export const ProfilesPage: React.FC = () => {
  const { user: me } = useAuth();
  const isAdmin = Boolean(me?.is_superadmin);
  const [profiles, setProfiles] = useState<JobProfile[]>([]);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ name: '', description: '' });
  const [itemModalProfile, setItemModalProfile] = useState<JobProfile | null>(null);
  const [itemForm, setItemForm] = useState({ system: '', system_role: '' });

  const load = useCallback(() => {
    setLoading(true);
    apiRequest<JobProfile[]>('/job-profiles/')
      .then(setProfiles)
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    load();
    if (isAdmin) {
      apiRequest<PaginatedResponse<SystemCatalog>>('/systems/?is_active=true')
        .then((r) => setSystems(r.results || []))
        .catch(() => {});
    }
  }, [load, isAdmin]);

  const createProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest('/job-profiles/', {
      method: 'POST',
      body: JSON.stringify({ name: form.name.trim(), description: form.description.trim(), is_active: true }),
    });
    setForm({ name: '', description: '' });
    setModalOpen(false);
    load();
  };

  const deleteProfile = async (id: string) => {
    if (!window.confirm('Usunąć ten profil stanowiskowy?')) return;
    await apiRequest(`/job-profiles/${id}/`, { method: 'DELETE' });
    load();
  };

  const addItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!itemModalProfile || !itemForm.system || !itemForm.system_role) return;
    await apiRequest('/job-profile-items/', {
      method: 'POST',
      body: JSON.stringify({
        profile: itemModalProfile.id,
        system: itemForm.system,
        system_role: itemForm.system_role,
      }),
    });
    setItemForm({ system: '', system_role: '' });
    setItemModalProfile(null);
    load();
  };

  const removeItem = async (itemId: string) => {
    await apiRequest(`/job-profile-items/${itemId}/`, { method: 'DELETE' });
    load();
  };

  const selectedSysRoles = systems.find((s) => s.id === itemForm.system)?.roles || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Profile stanowiskowe</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Szablony sugerowanych systemów i ról dla stanowisk. Wybór profilu nie pomija akceptacji właścicieli systemów.
          </p>
        </div>
        {isAdmin && (
          <button onClick={() => setModalOpen(true)} className="btn-primary text-xs">
            <Plus className="w-4 h-4" /> Dodaj profil
          </button>
        )}
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Ładowanie profili...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {profiles.map((p) => (
            <div key={p.id} className="card p-5 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div className="font-bold text-base">{p.name}</div>
                {isAdmin && (
                  <button onClick={() => deleteProfile(p.id)} className="text-slate-400 hover:text-red-600" title="Usuń profil">
                    <Trash2 className="w-4 h-4" />
                  </button>
                )}
              </div>
              <p className="text-xs text-slate-500">{p.description}</p>
              <div className="pt-2 border-t border-slate-100 dark:border-slate-800 space-y-1.5">
                {p.items.map((it) => (
                  <div key={it.id} className="text-xs flex items-center justify-between gap-2">
                    <span className="font-medium">{it.system_name}</span>
                    <div className="flex items-center gap-1.5">
                      <span className={it.is_privileged ? 'text-red-600 font-semibold' : 'text-slate-500'}>
                        {it.system_role_name}
                      </span>
                      {isAdmin && (
                        <button onClick={() => removeItem(it.id)} className="text-slate-400 hover:text-red-600" title="Usuń pozycję">
                          <Trash2 className="w-3 h-3" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
                {isAdmin && (
                  <button
                    onClick={() => {
                      setItemModalProfile(p);
                      setItemForm({ system: '', system_role: '' });
                    }}
                    className="text-xs text-psp-red hover:underline flex items-center gap-1 pt-1"
                  >
                    <Plus className="w-3.5 h-3.5" /> Dodaj system i rolę
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={createProfile} className="card max-w-md w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">Nowy profil stanowiskowy</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">Nazwa profilu *</label>
              <input required className="input-field" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Opis</label>
              <textarea rows={2} className="input-field" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Zapisz</button>
            </div>
          </form>
        </div>
      )}

      {itemModalProfile && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form onSubmit={addItem} className="card max-w-md w-full p-6 space-y-4">
            <h2 className="text-lg font-bold">Dodaj dostęp do: {itemModalProfile.name}</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">System *</label>
              <select required className="input-field" value={itemForm.system} onChange={(e) => setItemForm({ system: e.target.value, system_role: '' })}>
                <option value="">Wybierz system...</option>
                {systems.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Rola systemowa *</label>
              <select required disabled={!itemForm.system} className="input-field" value={itemForm.system_role} onChange={(e) => setItemForm({ ...itemForm, system_role: e.target.value })}>
                <option value="">Wybierz rolę...</option>
                {selectedSysRoles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
              </select>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setItemModalProfile(null)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Dodaj</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
