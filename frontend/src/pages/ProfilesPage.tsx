import React, { useEffect, useState } from 'react';
import { apiRequest } from '../api/client';

interface ProfileItem {
  id: string;
  system_name: string;
  system_code: string;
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
  const [profiles, setProfiles] = useState<JobProfile[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<JobProfile[]>('/job-profiles/')
      .then(setProfiles)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Profile stanowiskowe</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Szablony sugerowanych systemów i ról dla stanowisk. Wybór profilu nie pomija akceptacji właścicieli systemów.
        </p>
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Ładowanie profili...</div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {profiles.map((p) => (
            <div key={p.id} className="card p-5 space-y-3">
              <div className="font-bold text-base">{p.name}</div>
              <p className="text-xs text-slate-500">{p.description}</p>
              <div className="pt-2 border-t border-slate-100 dark:border-slate-800 space-y-1.5">
                {p.items.map((it) => (
                  <div key={it.id} className="text-xs flex items-center justify-between">
                    <span className="font-medium">{it.system_name}</span>
                    <span className={it.is_privileged ? 'text-red-600 font-semibold' : 'text-slate-500'}>
                      {it.system_role_name}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
