import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileCheck2, Lock, User as UserIcon } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

const DEMO_ACCOUNTS = [
  { username: 'superadmin.demo', role: 'Superadministrator' },
  { username: 'kierownik.jrg', role: 'Kierownik JRG Oświęcim' },
  { username: 'kierownik.op', role: 'Kierownik Wydz. Operacyjnego' },
  { username: 'wlasciciel.it', role: 'Właściciel systemów IT' },
  { username: 'admin.it', role: 'Administrator systemów IT' },
  { username: 'audytor.szbi', role: 'Audytor SZBI' },
  { username: 'jan.nowak', role: 'Użytkownik (JRG)' },
];

export const LoginPage: React.FC = () => {
  const { login, demoMode } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await login(username, password);
      navigate('/');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Błąd logowania.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-navy-950">
      {/* Left branding panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 text-white border-r border-white/10">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-psp-red flex items-center justify-center shadow-lg">
            <FileCheck2 className="w-6 h-6 text-white" />
          </div>
          <div>
            <div className="text-xl font-bold tracking-tight">eUprawnienia</div>
            <div className="text-xs text-slate-300">KP PSP Oświęcim</div>
          </div>
        </div>

        <div className="space-y-4 max-w-md">
          <h1 className="text-3xl font-bold leading-tight">
            Elektroniczny system zarządzania uprawnieniami
          </h1>
          <p className="text-slate-300 text-sm leading-relaxed">
            Pełny cykl życia dostępu do systemów informatycznych w Komendzie Powiatowej Państwowej Straży Pożarnej w Oświęcimiu – od wniosku, przez akceptację i realizację, aż po ewidencję, dokumenty PDF i dziennik audytowy.
          </p>
        </div>

        <div className="text-xs text-slate-400">
          Dostęp produkcyjny wyłącznie w sieci służbowej • Wersja Etap 1 (MVP)
        </div>
      </div>

      {/* Right login card */}
      <div className="flex-1 flex items-center justify-center p-6 bg-slate-50 dark:bg-slate-950">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-3 justify-center">
            <div className="w-10 h-10 rounded-xl bg-psp-red flex items-center justify-center">
              <FileCheck2 className="w-5 h-5 text-white" />
            </div>
            <div>
              <div className="font-bold text-lg">eUprawnienia</div>
              <div className="text-xs text-slate-500">KP PSP Oświęcim</div>
            </div>
          </div>

          <div className="card p-6 sm:p-8 space-y-5">
            <div>
              <h2 className="text-xl font-bold text-slate-900 dark:text-white">Logowanie</h2>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Wprowadź dane swojego konta, aby przejść do systemu.
              </p>
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="login-username" className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1.5">
                  Nazwa użytkownika
                </label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    id="login-username"
                    type="text"
                    required
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="input-field pl-9"
                    placeholder="np. jan.nowak"
                    autoComplete="username"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="login-password" className="block text-xs font-semibold text-slate-600 dark:text-slate-300 mb-1.5">
                  Hasło
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                  <input
                    id="login-password"
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="input-field pl-9"
                    placeholder="••••••••"
                    autoComplete="current-password"
                  />
                </div>
              </div>

              <button type="submit" disabled={submitting} className="btn-primary w-full py-2.5">
                {submitting ? 'Logowanie...' : 'Zaloguj się'}
              </button>
            </form>
          </div>

          {demoMode && (
            <div className="card p-4 border-amber-200 dark:border-amber-800/60 bg-amber-50/70 dark:bg-amber-950/20">
              <div className="text-xs font-semibold text-amber-900 dark:text-amber-300 mb-2">
                Tryb demonstracyjny (wyłącznie dev) – kliknij, aby uzupełnić:
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {DEMO_ACCOUNTS.map((acc) => (
                  <button
                    key={acc.username}
                    type="button"
                    onClick={() => {
                      setUsername(acc.username);
                      setPassword('DemoPass!2026');
                    }}
                    className="text-left px-2.5 py-1.5 rounded bg-white dark:bg-slate-900 border border-amber-200 dark:border-amber-800/60 hover:border-psp-red text-xs transition"
                  >
                    <div className="font-semibold text-slate-800 dark:text-slate-100">{acc.username}</div>
                    <div className="text-[11px] text-slate-500">{acc.role}</div>
                  </button>
                ))}
              </div>
              <div className="text-[11px] text-amber-800 dark:text-amber-400 mt-2">
                Hasło dla kont demonstracyjnych: <code className="font-mono font-semibold">DemoPass!2026</code>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
