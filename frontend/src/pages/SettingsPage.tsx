import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';
import { AppSetting } from '../types';

export const SettingsPage: React.FC = () => {
  const [settings, setSettings] = useState<AppSetting[]>([]);
  const [msg, setMsg] = useState('');

  const load = () => {
    apiRequest<AppSetting[]>('/settings/').then(setSettings);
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
          <div key={s.key} className="p-5 flex items-center justify-between gap-4">
            <div>
              <div className="font-mono text-sm font-semibold">{s.key}</div>
              <div className="text-xs text-slate-500 mt-0.5">{s.description}</div>
              <div className="text-xs text-slate-600 dark:text-slate-300 mt-1">
                Wartość: <code className="font-mono">{JSON.stringify(s.value)}</code>
              </div>
            </div>
            {'enabled' in s.value && (
              <button onClick={() => toggleBoolSetting(s)} className="btn-secondary text-xs shrink-0">
                {s.value.enabled ? 'Wyłącz' : 'Włącz'}
              </button>
            )}
          </div>
        ))}
      </div>

      <div className="card p-5 space-y-2">
        <div className="text-sm font-semibold">Kolejne etapy wdrożenia</div>
        <ul className="text-xs text-slate-600 dark:text-slate-400 space-y-1 list-disc pl-5">
          <li>Etap 2: Integracja z Active Directory (LDAPS), synchronizacja użytkowników, SMTP oraz importer XLSX/CSV.</li>
          <li>Etap 3: Interaktywna macierz uprawnień, okresowe przeglądy, profile stanowiskowe, zastępstwa, offboarding i raporty.</li>
          <li>Etap 4: Konfiguracja produkcyjna <code>docker-compose.prod.yml</code> dla serwera <code>kp-oswiecim-docker</code> oraz backup/restore.</li>
        </ul>
      </div>
    </div>
  );
};
