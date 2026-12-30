import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ArrowLeft, Plus, Trash2 } from 'lucide-react';
import { apiRequest } from '../api/client';
import { AccessRequest, PaginatedResponse, SystemCatalog, UserSummary } from '../types';

interface ItemDraft {
  system: string;
  system_role: string;
  operation_type: string;
  valid_until: string;
  item_notes: string;
}

interface JobProfileOption {
  id: string;
  name: string;
  items: { system: string; system_role: string }[];
}

export const RequestCreatePage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const qType = searchParams.get('request_type') || 'GRANT';
  const qUser = searchParams.get('subject_user') || '';
  const qSys = searchParams.get('system') || '';
  const qRole = searchParams.get('system_role') || '';

  const [users, setUsers] = useState<UserSummary[]>([]);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [profiles, setProfiles] = useState<JobProfileOption[]>([]);
  const [subjectUser, setSubjectUser] = useState(qUser);
  const [requestType, setRequestType] = useState(qType);
  const [justification, setJustification] = useState('');
  const [notes, setNotes] = useState('');
  const [submitImmediately, setSubmitImmediately] = useState(true);
  const [items, setItems] = useState<ItemDraft[]>([
    { system: qSys, system_role: qRole, operation_type: qType, valid_until: '', item_notes: '' },
  ]);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    Promise.all([
      apiRequest<PaginatedResponse<UserSummary>>('/users/?is_active=true'),
      apiRequest<PaginatedResponse<SystemCatalog>>('/systems/?is_active=true'),
      apiRequest<JobProfileOption[]>('/job-profiles/').catch(() => []),
    ]).then(([uRes, sRes, pRes]) => {
      setUsers(uRes.results || []);
      setSystems(sRes.results || []);
      setProfiles(pRes || []);
    });
  }, []);

  const applyProfile = (profileId: string) => {
    const prof = profiles.find((p) => p.id === profileId);
    if (!prof || prof.items.length === 0) return;
    setItems(
      prof.items.map((pi) => ({
        system: pi.system,
        system_role: pi.system_role,
        operation_type: requestType,
        valid_until: '',
        item_notes: `Z profilu: ${prof.name}`,
      }))
    );
  };

  const updateItem = (idx: number, patch: Partial<ItemDraft>) => {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, ...patch } : it)));
  };

  const addItem = () => {
    setItems((prev) => [
      ...prev,
      { system: '', system_role: '', operation_type: requestType, valid_until: '', item_notes: '' },
    ]);
  };

  const removeItem = (idx: number) => {
    if (items.length <= 1) return;
    setItems((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSaving(true);
    try {
      const created = await apiRequest<AccessRequest>('/requests/', {
        method: 'POST',
        body: JSON.stringify({
          subject_user: subjectUser,
          request_type: requestType,
          justification,
          notes,
          submit_immediately: submitImmediately,
          items: items.map((it) => ({
            system: it.system,
            system_role: it.system_role,
            operation_type: it.operation_type || requestType,
            valid_until: it.valid_until || null,
            item_notes: it.item_notes,
          })),
        }),
      });
      navigate(`/requests/${created.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nie udało się utworzyć wniosku.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-5 max-w-4xl">
      <button onClick={() => navigate('/requests')} className="btn-secondary text-xs">
        <ArrowLeft className="w-3.5 h-3.5" /> Powrót do listy
      </button>

      <div>
        <h1 className="text-2xl font-bold">Nowy wniosek o uprawnienia</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Jeden wniosek może obejmować wiele systemów i ról. Każda pozycja posiada niezależną ścieżkę akceptacji i realizacji.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        <div className="card p-6 space-y-4">
          <h2 className="text-base font-semibold">1. Dane podstawowe</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Osoba objęta wnioskiem *</label>
              <select
                required
                className="input-field"
                value={subjectUser}
                onChange={(e) => setSubjectUser(e.target.value)}
              >
                <option value="">Wybierz osobę...</option>
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.full_display_name} ({u.org_unit_short || 'brak komórki'})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Typ operacji *</label>
              <select
                className="input-field"
                value={requestType}
                onChange={(e) => setRequestType(e.target.value)}
              >
                <option value="GRANT">Nadanie uprawnień</option>
                <option value="MODIFY">Modyfikacja uprawnień</option>
                <option value="REVOKE">Odebranie uprawnień</option>
                <option value="EXTEND">Przedłużenie uprawnień czasowych</option>
                <option value="BULK_REVOKE">Zbiorcze odebranie uprawnień</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">Uzasadnienie służbowe *</label>
            <textarea
              required
              rows={3}
              className="input-field"
              placeholder="Opisz powód nadania, zmiany lub odebrania uprawnień..."
              value={justification}
              onChange={(e) => setJustification(e.target.value)}
            />
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">Uwagi dodatkowe</label>
            <input
              type="text"
              className="input-field"
              placeholder="Opcjonalne uwagi dla właściciela lub administratora"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
        </div>

        <div className="card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-semibold">2. Pozycje wniosku (systemy i role)</h2>
            <div className="flex flex-wrap items-center gap-2">
              {profiles.length > 0 && (
                <select
                  className="input-field w-auto text-xs py-1.5"
                  defaultValue=""
                  onChange={(e) => {
                    if (e.target.value) applyProfile(e.target.value);
                    e.target.value = '';
                  }}
                >
                  <option value="">Wczytaj z profilu stanowiskowego...</option>
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.items.length})
                    </option>
                  ))}
                </select>
              )}
              <button type="button" onClick={addItem} className="btn-secondary text-xs">
                <Plus className="w-3.5 h-3.5" /> Dodaj pozycję
              </button>
            </div>
          </div>

          <div className="space-y-3">
            {items.map((it, idx) => {
              const selectedSys = systems.find((s) => s.id === it.system);
              const roles = selectedSys?.roles || [];
              return (
                <div
                  key={idx}
                  className="p-4 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50/70 dark:bg-slate-800/40 space-y-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-600 dark:text-slate-300">
                      Pozycja #{idx + 1}
                    </span>
                    {items.length > 1 && (
                      <button
                        type="button"
                        onClick={() => removeItem(idx)}
                        className="text-xs text-red-600 hover:underline flex items-center gap-1"
                      >
                        <Trash2 className="w-3.5 h-3.5" /> Usuń
                      </button>
                    )}
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    <div>
                      <label className="block text-xs font-medium mb-1">System *</label>
                      <select
                        required
                        className="input-field"
                        value={it.system}
                        onChange={(e) => updateItem(idx, { system: e.target.value, system_role: '' })}
                      >
                        <option value="">Wybierz system...</option>
                        {systems.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} ({s.code})
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Rola / zakres *</label>
                      <select
                        required
                        className="input-field"
                        disabled={!it.system}
                        value={it.system_role}
                        onChange={(e) => updateItem(idx, { system_role: e.target.value })}
                      >
                        <option value="">Wybierz rolę...</option>
                        {roles.map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.name} {r.is_privileged ? '(uprzywilejowana)' : ''}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-xs font-medium mb-1">Ważne do (opcjonalnie)</label>
                      <input
                        type="date"
                        className="input-field"
                        value={it.valid_until}
                        onChange={(e) => updateItem(idx, { valid_until: e.target.value })}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-4">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700 dark:text-slate-300">
            <input
              type="checkbox"
              checked={submitImmediately}
              onChange={(e) => setSubmitImmediately(e.target.checked)}
              className="rounded border-slate-300 text-psp-red focus:ring-psp-red"
            />
            Przekaż od razu do akceptacji właścicieli systemów
          </label>
          <div className="flex items-center gap-2">
            <button type="button" onClick={() => navigate('/requests')} className="btn-secondary">
              Anuluj
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? 'Zapisywanie...' : submitImmediately ? 'Złóż wniosek' : 'Zapisz jako roboczy'}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
};
