import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { AppSetting } from '../types';

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<AppSetting[]>([]);
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState('');

  const load = () => {
    apiRequest<AppSetting[]>('/settings/').then((list) => {
      setSettings(list);
      const d: Record<string, string> = {};
      list.forEach((s) => {
        if ('seconds' in s.value) d[s.key] = String(s.value.seconds);
        if ('days' in s.value) d[s.key] = String(s.value.days);
      });
      setDrafts(d);
    });
  };

  useEffect(() => {
    load();
  }, []);

  const toggleBoolSetting = async (s: AppSetting) => {
    const current = Boolean(s.value?.enabled);
    await apiRequest(`/settings/${s.key}/`, {
      method: 'PATCH',
      body: JSON.stringify({ value: { enabled: !current } }),
    });
    setMsg(`Zaktualizowano ustawienie: ${s.key}`);
    load();
  };

  const saveNumberSetting = async (s: AppSetting, field: 'seconds' | 'days') => {
    const val = Number(drafts[s.key]);
    if (!Number.isFinite(val) || val < 1) return;
    await apiRequest(`/settings/${s.key}/`, {
      method: 'PATCH',
      body: JSON.stringify({ value: { [field]: Math.round(val) } }),
    });
    setMsg(`Zapisano wartość dla: ${s.key}`);
    load();
  };

  return (
    <div className="space-y-5 max-w-3xl">
      <div>
        <h1 className="text-2xl font-bold">Ustawienia aplikacji</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Konfiguracja polityk bezpieczeństwa, rozdzielenia obowiązków (SoD) i parametrów systemowych.
        </p>
      </div>

      {msg && (
        <div className="p-3 rounded-lg bg-emerald-50 border border-emerald-200 text-sm text-emerald-800">
          {msg}
        </div>
      )}

      <div className="card divide-y divide-slate-200 dark:divide-slate-800">
        {settings.map((s) => (
          <div key={s.key} className="p-5 flex flex-wrap items-center justify-between gap-4">
            <div className="min-w-[220px] flex-1">
              <div className="font-mono text-sm font-semibold">{s.key}</div>
              <div className="text-xs text-slate-500 mt-0.5">{s.description}</div>
              <div className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                Aktualna wartość: <code className="font-mono">{JSON.stringify(s.value)}</code>
              </div>
            </div>
            {'enabled' in s.value && (
              <button onClick={() => toggleBoolSetting(s)} className="btn-secondary text-xs shrink-0">
                {s.value.enabled ? 'Wyłącz' : 'Włącz'}
              </button>
            )}
            {'seconds' in s.value && (
              <div className="flex items-center gap-2 shrink-0">
                <input
                  type="number"
                  min={60}
                  className="input-field w-28 text-xs"
                  value={drafts[s.key] || ''}
                  onChange={(e) => setDrafts((p) => ({ ...p, [s.key]: e.target.value }))}
                />
                <button onClick={() => saveNumberSetting(s, 'seconds')} className="btn-primary text-xs">
                  Zapisz
                </button>
              </div>
            )}
            {'days' in s.value && (
              <div className="flex items-center gap-2 shrink-0">
                <input
                  type="number"
                  min={1}
                  className="input-field w-24 text-xs"
                  value={drafts[s.key] || ''}
                  onChange={(e) => setDrafts((p) => ({ ...p, [s.key]: e.target.value }))}
                />
                <button onClick={() => saveNumberSetting(s, 'days')} className="btn-primary text-xs">
                  Zapisz
                </button>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
