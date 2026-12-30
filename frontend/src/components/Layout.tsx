import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Bell,
  Building2,
  CheckCircle2,
  ClipboardCheck,
  ClipboardList,
  Database,
  FileCheck2,
  FileText,
  Grid3x3,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Plug,
  Server,
  Settings,
  ShieldCheck,
  Sun,
  UserCheck,
  UserCog,
  UserMinus,
  Users,
  Wrench,
  X,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { apiRequest } from '../api/client';
import { NotificationItem, PaginatedResponse } from '../types';

interface NavEntry {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  visible: boolean;
}

export const Layout: React.FC = () => {
  const { user, logout, hasRole, demoMode } = useAuth();
  const { dark, toggle } = useTheme();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  useEffect(() => {
    apiRequest<PaginatedResponse<NotificationItem>>('/notifications/')
      .then((res) => setNotifications(res.results || []))
      .catch(() => {});
  }, []);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const markAllRead = async () => {
    await apiRequest('/notifications/mark_all_read/', { method: 'POST' });
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  const navItems: NavEntry[] = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, visible: true },
    { to: '/my-entitlements', label: 'Moje uprawnienia', icon: ShieldCheck, visible: true },
    { to: '/requests', label: 'Wnioski', icon: ClipboardList, visible: true },
    {
      to: '/approvals',
      label: 'Moje akceptacje',
      icon: CheckCircle2,
      visible: hasRole('SYSTEM_OWNER'),
    },
    {
      to: '/fulfillments',
      label: 'Zadania do realizacji',
      icon: Wrench,
      visible: hasRole('SYSTEM_ADMIN'),
    },
    { to: '/entitlements', label: 'Ewidencja uprawnień', icon: Database, visible: true },
    { to: '/matrix', label: 'Macierz uprawnień', icon: Grid3x3, visible: true },
    { to: '/users', label: 'Osoby', icon: Users, visible: true },
    { to: '/organization', label: 'Struktura organizacyjna', icon: Building2, visible: true },
    { to: '/systems', label: 'Systemy', icon: Server, visible: true },
    { to: '/profiles', label: 'Profile stanowiskowe', icon: UserCog, visible: true },
    {
      to: '/reviews',
      label: 'Przeglądy',
      icon: ClipboardCheck,
      visible: hasRole('SYSTEM_OWNER') || hasRole('AUDITOR'),
    },
    {
      to: '/substitutions',
      label: 'Zastępstwa',
      icon: UserCheck,
      visible: true,
    },
    {
      to: '/offboarding',
      label: 'Offboarding',
      icon: UserMinus,
      visible: hasRole('ORG_MANAGER') || hasRole('AUDITOR') || Boolean(user?.is_superadmin),
    },
    { to: '/documents', label: 'Dokumenty', icon: FileText, visible: true },
    {
      to: '/reports',
      label: 'Raporty',
      icon: BarChart3,
      visible: hasRole('AUDITOR') || hasRole('SYSTEM_OWNER') || hasRole('ORG_MANAGER') || Boolean(user?.is_superadmin),
    },
    {
      to: '/audit',
      label: 'Dziennik audytowy',
      icon: History,
      visible: hasRole('AUDITOR'),
    },
    {
      to: '/integrations',
      label: 'Integracje i import',
      icon: Plug,
      visible: Boolean(user?.is_superadmin),
    },
    {
      to: '/settings',
      label: 'Ustawienia',
      icon: Settings,
      visible: Boolean(user?.is_superadmin),
    },
  ];

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const sidebarContent = (
    <div className="flex flex-col h-full bg-navy-950 text-slate-100">
      <div className="px-5 py-5 border-b border-white/10 flex items-center justify-between">
        <Link to="/" className="flex items-center gap-3" onClick={() => setSidebarOpen(false)}>
          <div className="w-9 h-9 rounded-lg bg-psp-red flex items-center justify-center shadow-sm">
            <FileCheck2 className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="font-bold text-base tracking-tight leading-tight">eUprawnienia</div>
            <div className="text-[11px] text-slate-400 font-medium">KP PSP Oświęcim</div>
          </div>
        </Link>
        <button
          className="lg:hidden p-1 text-slate-400 hover:text-white"
          onClick={() => setSidebarOpen(false)}
          aria-label="Zamknij menu"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {navItems
          .filter((n) => n.visible)
          .map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-psp-red text-white shadow-sm'
                      : 'text-slate-300 hover:bg-white/10 hover:text-white'
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </NavLink>
            );
          })}
      </nav>

      <div className="p-4 border-t border-white/10 space-y-2">
        {demoMode && (
          <div className="text-[11px] px-2.5 py-1.5 rounded bg-amber-500/20 text-amber-200 border border-amber-400/30">
            Tryb demonstracyjny (dev)
          </div>
        )}
        <div className="text-xs text-slate-400 truncate">
          <div className="font-semibold text-slate-200 truncate">{user?.full_display_name}</div>
          <div className="truncate">{user?.position || user?.org_unit_short || user?.username}</div>
        </div>
        <button
          onClick={handleLogout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-xs font-medium bg-white/10 hover:bg-psp-red text-white transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          Wyloguj się
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full shadow-2xl">{sidebarContent}</div>
          <div className="flex-1 bg-black/50" onClick={() => setSidebarOpen(false)} />
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-14 bg-white dark:bg-slate-900 border-b border-slate-200 dark:border-slate-800 px-4 lg:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              onClick={() => setSidebarOpen(true)}
              aria-label="Otwórz menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="text-sm text-slate-500 dark:text-slate-400 hidden sm:block">
              Komenda Powiatowa Państwowej Straży Pożarnej w Oświęcimiu
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href="/api/docs/"
              target="_blank"
              rel="noreferrer"
              className="hidden md:inline-flex text-xs font-medium px-2.5 py-1.5 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              API (Swagger)
            </a>

            <button
              onClick={toggle}
              className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
              title="Przełącz motyw"
              aria-label="Przełącz motyw"
            >
              {dark ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="p-2 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 relative"
                aria-label="Powiadomienia"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-psp-red" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 card shadow-xl z-40 overflow-hidden">
                  <div className="px-4 py-2.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase text-slate-500">
                      Powiadomienia ({unreadCount})
                    </span>
                    {unreadCount > 0 && (
                      <button onClick={markAllRead} className="text-xs text-psp-red hover:underline">
                        Oznacz przeczytane
                      </button>
                    )}
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                    {notifications.length === 0 ? (
                      <div className="p-4 text-xs text-slate-500">Brak powiadomień.</div>
                    ) : (
                      notifications.slice(0, 8).map((n) => (
                        <div
                          key={n.id}
                          onClick={() => {
                            setNotifOpen(false);
                            if (n.target_url) navigate(n.target_url);
                          }}
                          className={`p-3 text-xs cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800 ${
                            n.is_read ? 'opacity-70' : 'bg-psp-light/40 dark:bg-psp-red/10'
                          }`}
                        >
                          <div className="font-semibold text-slate-800 dark:text-slate-100">{n.title}</div>
                          <div className="text-slate-500 dark:text-slate-400 mt-0.5">{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
