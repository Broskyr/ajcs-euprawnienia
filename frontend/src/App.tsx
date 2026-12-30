import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { Layout } from './components/Layout';
import { LoginPage } from './pages/LoginPage';
import { DashboardPage } from './pages/DashboardPage';
import { MyEntitlementsPage } from './pages/MyEntitlementsPage';
import { RequestsPage } from './pages/RequestsPage';
import { RequestCreatePage } from './pages/RequestCreatePage';
import { RequestDetailPage } from './pages/RequestDetailPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { FulfillmentsPage } from './pages/FulfillmentsPage';
import { EntitlementsPage } from './pages/EntitlementsPage';
import { UsersPage } from './pages/UsersPage';
import { OrgStructurePage } from './pages/OrgStructurePage';
import { SystemsPage } from './pages/SystemsPage';
import { DocumentsPage } from './pages/DocumentsPage';
import { AuditLogPage } from './pages/AuditLogPage';
import { SettingsPage } from './pages/SettingsPage';
import { IntegrationsPage } from './pages/IntegrationsPage';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        Ładowanie aplikacji eUprawnienia...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
};

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="my-entitlements" element={<MyEntitlementsPage />} />
              <Route path="requests" element={<RequestsPage />} />
              <Route path="requests/new" element={<RequestCreatePage />} />
              <Route path="requests/:id" element={<RequestDetailPage />} />
              <Route path="approvals" element={<ApprovalsPage />} />
              <Route path="fulfillments" element={<FulfillmentsPage />} />
              <Route path="entitlements" element={<EntitlementsPage />} />
              <Route path="users" element={<UsersPage />} />
              <Route path="organization" element={<OrgStructurePage />} />
              <Route path="systems" element={<SystemsPage />} />
              <Route path="documents" element={<DocumentsPage />} />
              <Route path="documents/verify/:token" element={<DocumentsPage />} />
              <Route path="audit" element={<AuditLogPage />} />
              <Route path="integrations" element={<IntegrationsPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
