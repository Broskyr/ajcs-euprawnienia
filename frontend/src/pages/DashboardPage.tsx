import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Server,
  ShieldAlert,
  ShieldCheck,
  Users,
  Wrench,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest } from '../api/client';
import { DashboardData } from '../types';
import { StatusBadge } from '../components/StatusBadge';

export const DashboardPage: React.FC = () => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<DashboardData>('/dashboard/')
      .then(setData)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="text-sm text-slate-500 py-8">Ładowanie panelu głównego...</div>;
  }

  if (!data) {
    return <div className="text-sm text-red-600 py-8">Nie udało się pobrać danych panelu.</div>;
  }

  const k = data.kpis;
  const kpiCards = [
    { label: 'Aktywni użytkownicy', value: k.active_users, icon: Users, to: '/users', color: 'text-navy-900 dark:text-sky-300' },
    { label: 'Systemy w katalogu', value: k.systems_count, icon: Server, to: '/systems', color: 'text-navy-900 dark:text-sky-300' },
    { label: 'Aktywne uprawnienia', value: k.active_entitlements, icon: ShieldCheck, to: '/entitlements', color: 'text-emerald-600' },
    { label: 'Wnioski do akceptacji', value: k.pending_approvals, icon: CheckCircle2, to: '/approvals', color: 'text-amber-600' },
    { label: 'Zadania do realizacji', value: k.pending_fulfillments, icon: Wrench, to: '/fulfillments', color: 'text-indigo-600' },
    { label: 'Wygasające dostępy', value: k.expiring_entitlements, icon: Clock, to: '/entitlements?status=EXPIRING', color: 'text-amber-600' },
    { label: 'Wygasłe – nieodebrane', value: k.expired_not_revoked, icon: AlertTriangle, to: '/entitlements?status=EXPIRED_NOT_REVOKED', color: 'text-psp-red' },
    { label: 'Nieaktywni z dostępem', value: k.inactive_with_access, icon: ShieldAlert, to: '/entitlements', color: 'text-psp-red' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900 dark:text-white">Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Przegląd stanu uprawnień, zadań oraz alertów bezpieczeństwa w zakresie Twojej roli.
          </p>
        </div>
        <Link to="/requests/new" className="btn-primary">
          Nowy wniosek
        </Link>
      </div>

      {/* KPI cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpiCards.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.label}
              to={card.to}
              className="card p-4 hover:border-psp-red/40 transition-colors flex items-center justify-between"
            >
              <div>
                <div className="text-xs font-medium text-slate-500 dark:text-slate-400">{card.label}</div>
                <div className={`text-2xl font-bold mt-1 ${card.color}`}>{card.value}</div>
              </div>
              <div className="w-10 h-10 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
                <Icon className={`w-5 h-5 ${card.color}`} />
              </div>
            </Link>
          );
        })}
      </div>

      {/* Alerts */}
      {data.alerts.length > 0 && (
        <div className="card p-4 space-y-2 border-red-200 dark:border-red-900/50">
          <div className="text-sm font-semibold text-psp-red flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" />
            Alerty bezpieczeństwa cyklu życia dostępów
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {data.alerts.map((al, i) => (
              <Link
                key={i}
                to={al.target_url}
                className="p-3 rounded-lg bg-red-50/70 dark:bg-red-950/30 border border-red-100 dark:border-red-900/50 hover:border-psp-red flex items-center justify-between gap-2"
              >
                <div>
                  <div className="text-xs font-semibold text-red-900 dark:text-red-300">{al.title}</div>
                  <div className="text-xs text-red-700 dark:text-red-400 mt-0.5">{al.message}</div>
                </div>
                <ArrowRight className="w-4 h-4 text-psp-red shrink-0" />
              </Link>
            ))}
          </div>
        </div>
      )}

      {/* Chart + Tasks */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="card p-5 lg:col-span-2">
          <h2 className="text-base font-semibold mb-4">Statusy wniosków</h2>
          {data.status_chart.length === 0 ? (
            <div className="text-sm text-slate-500 py-12 text-center">Brak wniosków w Twoim zakresie.</div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.status_chart}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} interval={0} angle={-10} height={50} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Liczba wniosków" fill="#b91c1c" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card p-5 flex flex-col">
          <h2 className="text-base font-semibold mb-3">Zadania oczekujące</h2>
          {data.tasks.length === 0 ? (
            <div className="text-sm text-slate-500 py-8 text-center">
              Brak zadań oczekujących na Twoje działanie.
            </div>
          ) : (
            <div className="space-y-2">
              {data.tasks.map((t) => (
                <Link
                  key={t.id}
                  to={t.target_url}
                  className="block p-3 rounded-lg border border-slate-200 dark:border-slate-800 hover:border-psp-red transition"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-900 dark:text-slate-100 truncate">
                      {t.title}
                    </span>
                    <StatusBadge
                      status={t.type === 'APPROVAL' ? 'PENDING_APPROVAL' : 'PENDING_FULFILLMENT'}
                      label={t.type === 'APPROVAL' ? 'Akceptacja' : 'Realizacja'}
                    />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">{t.subtitle}</div>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Recent events */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800">
          <h2 className="text-base font-semibold">Ostatnie zdarzenia</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Data</th>
                <th className="table-head">Zdarzenie</th>
                <th className="table-head">Aktor</th>
                <th className="table-head">Obiekt / status</th>
                <th className="table-head">Wynik</th>
              </tr>
            </thead>
            <tbody>
              {data.recent_events.length === 0 ? (
                <tr>
                  <td colSpan={5} className="table-cell text-center text-slate-500">
                    Brak ostatnich zdarzeń.
                  </td>
                </tr>
              ) : (
                data.recent_events.map((ev) => (
                  <tr key={ev.id}>
                    <td className="table-cell whitespace-nowrap text-xs text-slate-500">
                      {new Date(ev.created_at).toLocaleString('pl-PL')}
                    </td>
                    <td className="table-cell font-medium">{ev.action}</td>
                    <td className="table-cell">{ev.actor}</td>
                    <td className="table-cell">{ev.object_type}</td>
                    <td className="table-cell">
                      <StatusBadge status={ev.result} />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
