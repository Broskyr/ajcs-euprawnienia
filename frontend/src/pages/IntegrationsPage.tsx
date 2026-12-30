import React, { useEffect, useState } from 'react';
import { CheckCircle2, Mail, Play, RefreshCw, ShieldAlert, Upload, Users } from 'lucide-react';
import { apiRequest } from '../api/client';
import { PaginatedResponse } from '../types';
import { StatusBadge } from '../components/StatusBadge';

interface ADStatus {
  enabled: boolean;
  demo_simulation_available: boolean;
  server_uri: string;
  base_dn: string;
  source_domain: string;
  allowed_ous: string[];
  verify_tls: boolean;
  has_ca_cert: boolean;
  has_bind_credentials: boolean;
  sync_interval_minutes: number;
}

interface SyncHistoryItem {
  id: string;
  source_display: string;
  sync_mode: string;
  status: string;
  status_display: string;
  triggered_by_name: string;
  created_count: number;
  updated_count: number;
  disabled_count: number;
  error_count: number;
  error_message: string;
  started_at: string;
}

interface SMTPStatus {
  enabled: boolean;
  notifications_enabled?: boolean;
  backend: string;
  host: string;
  port: number;
  use_tls: boolean;
  use_ssl?: boolean;
  from_email: string;
  has_credentials: boolean;
  expiring_warning_days?: number;
  review_reminder_days_before?: number;
  app_base_url?: string;
}

interface ReminderResult {
  dry_run: boolean;
  date: string;
  status_refreshed_count: number;
  recipients_count: number;
  sent_count: number;
  error_count: number;
  recipients: {
    username: string;
    email: string;
    expired: number;
    inactive: number;
    reviews: number;
    expiring: number;
  }[];
}

interface ImportResult {
  job_id: string;
  filename: string;
  dry_run: boolean;
  headers: string[];
  preview: Record<string, string>[];
  total_rows: number;
  valid_rows: number;
  created_count: number;
  updated_count: number;
  error_count: number;
  errors: { row: number; error: string }[];
}

interface ADGroupMappingItem {
  id: string;
  ad_group_dn: string;
  role: string;
  role_name: string;
  org_unit_short: string | null;
  system_name: string | null;
  is_active: boolean;
}

interface RoleDef {
  id: string;
  code: string;
  name: string;
}

export const IntegrationsPage: React.FC = () => {
  const [tab, setTab] = useState<'ad' | 'smtp' | 'import'>('ad');

  // AD state
  const [adStatus, setAdStatus] = useState<ADStatus | null>(null);
  const [syncHistory, setSyncHistory] = useState<SyncHistoryItem[]>([]);
  const [mappings, setMappings] = useState<ADGroupMappingItem[]>([]);
  const [roles, setRoles] = useState<RoleDef[]>([]);
  const [mappingForm, setMappingForm] = useState({ ad_group_dn: '', role: '' });
  const [adMsg, setAdMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [adBusy, setAdBusy] = useState(false);

  // SMTP state
  const [smtpStatus, setSmtpStatus] = useState<SMTPStatus | null>(null);
  const [smtpRecipient, setSmtpRecipient] = useState('');
  const [smtpMsg, setSmtpMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [smtpBusy, setSmtpBusy] = useState(false);
  const [reminderResult, setReminderResult] = useState<ReminderResult | null>(null);

  // Import state
  const [importType, setImportType] = useState('entitlements');
  const [file, setFile] = useState<File | null>(null);
  const [importResult, setImportResult] = useState<ImportResult | null>(null);
  const [importError, setImportError] = useState('');
  const [importBusy, setImportBusy] = useState(false);

  const loadAD = () => {
    apiRequest<ADStatus>('/integrations/ad/status/').then(setAdStatus).catch(() => {});
    apiRequest<PaginatedResponse<SyncHistoryItem>>('/integrations/sync-history/')
      .then((res) => setSyncHistory(res.results || []))
      .catch(() => {});
    apiRequest<ADGroupMappingItem[]>('/integrations/ad-group-mappings/')
      .then((res) => setMappings(Array.isArray(res) ? res : []))
      .catch(() => {});
    apiRequest<RoleDef[]>('/roles/').then(setRoles).catch(() => {});
  };

  const handleAddMapping = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!mappingForm.ad_group_dn.trim() || !mappingForm.role) return;
    setAdMsg(null);
    try {
      await apiRequest('/integrations/ad-group-mappings/', {
        method: 'POST',
        body: JSON.stringify({
          ad_group_dn: mappingForm.ad_group_dn.trim(),
          role: mappingForm.role,
          is_active: true,
        }),
      });
      setMappingForm({ ad_group_dn: '', role: '' });
      setAdMsg({ ok: true, text: 'Dodano mapowanie grupy AD na rolę.' });
      loadAD();
    } catch (err) {
      setAdMsg({ ok: false, text: err instanceof Error ? err.message : 'Błąd zapisu mapowania.' });
    }
  };

  const handleDeleteMapping = async (id: string) => {
    if (!window.confirm('Usunąć to mapowanie grupy AD?')) return;
    await apiRequest(`/integrations/ad-group-mappings/${id}/`, { method: 'DELETE' });
    loadAD();
  };

  const loadSMTP = () => {
    apiRequest<SMTPStatus>('/integrations/smtp/status/').then(setSmtpStatus).catch(() => {});
  };

  useEffect(() => {
    loadAD();
    loadSMTP();
  }, []);

  const handleTestAD = async () => {
    setAdBusy(true);
    setAdMsg(null);
    try {
      const res = await apiRequest<{ ok: boolean; message: string }>('/integrations/ad/test/', {
        method: 'POST',
      });
      setAdMsg({ ok: res.ok, text: res.message });
    } catch (err) {
      setAdMsg({ ok: false, text: err instanceof Error ? err.message : 'Błąd testu AD.' });
    } finally {
      setAdBusy(false);
    }
  };

  const handleSyncAD = async (mode: 'FULL' | 'INCREMENTAL') => {
    setAdBusy(true);
    setAdMsg(null);
    try {
      const res = await apiRequest<SyncHistoryItem>('/integrations/ad/sync/', {
        method: 'POST',
        body: JSON.stringify({ mode }),
      });
      setAdMsg({
        ok: res.status !== 'FAILED',
        text:
          res.status === 'FAILED'
            ? `Błąd synchronizacji: ${res.error_message}`
            : `Synchronizacja zakończona (${res.source_display}): utworzono ${res.created_count}, zaktualizowano ${res.updated_count}, wyłączonych ${res.disabled_count}.`,
      });
      loadAD();
    } catch (err) {
      setAdMsg({ ok: false, text: err instanceof Error ? err.message : 'Błąd synchronizacji AD.' });
    } finally {
      setAdBusy(false);
    }
  };

  const handleTestSMTP = async (e: React.FormEvent) => {
    e.preventDefault();
    setSmtpBusy(true);
    setSmtpMsg(null);
    try {
      const res = await apiRequest<{ ok: boolean; message: string }>('/integrations/smtp/test/', {
        method: 'POST',
        body: JSON.stringify({ recipient: smtpRecipient }),
      });
      setSmtpMsg({ ok: res.ok, text: res.message });
    } catch (err) {
      setSmtpMsg({ ok: false, text: err instanceof Error ? err.message : 'Błąd wysyłki SMTP.' });
    } finally {
      setSmtpBusy(false);
    }
  };

  const handleSendReminders = async (dryRun: boolean) => {
    setSmtpBusy(true);
    setSmtpMsg(null);
    try {
      const res = await apiRequest<ReminderResult>('/integrations/smtp/send-reminders/', {
        method: 'POST',
        body: JSON.stringify({ dry_run: dryRun }),
      });
      setReminderResult(res);
      setSmtpMsg({
        ok: res.error_count === 0,
        text: dryRun
          ? `Podgląd (dry-run): znaleziono ${res.recipients_count} odbiorców do powiadomienia.`
          : `Wysłano ${res.sent_count} z ${res.recipients_count} wiadomości o terminach (błędy: ${res.error_count}).`,
      });
    } catch (err) {
      setSmtpMsg({ ok: false, text: err instanceof Error ? err.message : 'Błąd wysyłki przypomnień.' });
    } finally {
      setSmtpBusy(false);
    }
  };

  const handleRunImport = async (dryRun: boolean) => {
    if (!file) {
      setImportError('Wybierz plik CSV lub XLSX.');
      return;
    }
    setImportBusy(true);
    setImportError('');
    try {
      const fd = new FormData();
      fd.append('file', file);
      fd.append('import_type', importType);
      fd.append('dry_run', String(dryRun));
      const res = await apiRequest<ImportResult>('/integrations/import/', {
        method: 'POST',
        body: fd,
      });
      setImportResult(res);
    } catch (err) {
      setImportError(err instanceof Error ? err.message : 'Błąd importu.');
    } finally {
      setImportBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Integracje i import danych</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Active Directory (LDAPS), powiadomienia e-mail (SMTP) oraz importer arkuszy XLSX/CSV z trybem próbnym.
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 dark:border-slate-800 pb-2">
        <button
          onClick={() => setTab('ad')}
          className={tab === 'ad' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}
        >
          <Users className="w-3.5 h-3.5" /> Active Directory (LDAPS)
        </button>
        <button
          onClick={() => setTab('smtp')}
          className={tab === 'smtp' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}
        >
          <Mail className="w-3.5 h-3.5" /> Powiadomienia SMTP
        </button>
        <button
          onClick={() => setTab('import')}
          className={tab === 'import' ? 'btn-primary text-xs' : 'btn-secondary text-xs'}
        >
          <Upload className="w-3.5 h-3.5" /> Import danych (XLSX / CSV)
        </button>
      </div>

      {tab === 'ad' && (
        <div className="space-y-5">
          {adMsg && (
            <div
              className={`p-3 rounded-lg text-sm border flex items-center gap-2 ${
                adMsg.ok
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/30 dark:border-emerald-800 dark:text-emerald-300'
                  : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/30 dark:border-red-800 dark:text-red-300'
              }`}
            >
              {adMsg.ok ? <CheckCircle2 className="w-4 h-4" /> : <ShieldAlert className="w-4 h-4" />}
              <span>{adMsg.text}</span>
            </div>
          )}

          <div className="card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold">Status konfiguracji AD / LDAPS</h2>
                <p className="text-xs text-slate-500">
                  Hasło konta technicznego przechowywane jest wyłącznie jako sekret wdrożeniowy (zmienna środowiskowa).
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button disabled={adBusy} onClick={handleTestAD} className="btn-secondary text-xs">
                  <Play className="w-3.5 h-3.5" /> Test połączenia
                </button>
                <button disabled={adBusy} onClick={() => handleSyncAD('INCREMENTAL')} className="btn-navy text-xs">
                  <RefreshCw className="w-3.5 h-3.5" /> Sync przyrostowa
                </button>
                <button disabled={adBusy} onClick={() => handleSyncAD('FULL')} className="btn-primary text-xs">
                  <RefreshCw className="w-3.5 h-3.5" /> Sync pełna
                </button>
              </div>
            </div>

            {adStatus && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs pt-2 border-t border-slate-100 dark:border-slate-800">
                <div><span className="text-slate-500">AD aktywne:</span> <strong>{adStatus.enabled ? 'Tak' : 'Nie'}</strong></div>
                <div><span className="text-slate-500">Symulacja demo (dev):</span> <strong>{adStatus.demo_simulation_available ? 'Dostępna' : 'Wyłączona'}</strong></div>
                <div><span className="text-slate-500">Serwer LDAPS:</span> <strong className="font-mono">{adStatus.server_uri}</strong></div>
                <div><span className="text-slate-500">Base DN:</span> <strong className="font-mono">{adStatus.base_dn}</strong></div>
                <div><span className="text-slate-500">Weryfikacja TLS:</span> <strong>{adStatus.verify_tls ? 'Wymagana' : 'Wyłączona'}</strong></div>
                <div><span className="text-slate-500">Harmonogram:</span> <strong>co {adStatus.sync_interval_minutes} min</strong></div>
              </div>
            )}
          </div>

          <div className="card overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-200 dark:border-slate-800 font-semibold text-sm">
              Historia synchronizacji
            </div>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr>
                    <th className="table-head">Data</th>
                    <th className="table-head">Źródło</th>
                    <th className="table-head">Tryb</th>
                    <th className="table-head">Status</th>
                    <th className="table-head">Nowi / Zakt. / Wył.</th>
                    <th className="table-head">Uruchomił</th>
                  </tr>
                </thead>
                <tbody>
                  {syncHistory.length === 0 ? (
                    <tr><td colSpan={6} className="table-cell text-center text-slate-500">Brak zapisanych synchronizacji.</td></tr>
                  ) : (
                    syncHistory.map((s) => (
                      <tr key={s.id}>
                        <td className="table-cell whitespace-nowrap text-xs">{new Date(s.started_at).toLocaleString('pl-PL')}</td>
                        <td className="table-cell">{s.source_display}</td>
                        <td className="table-cell font-mono text-xs">{s.sync_mode}</td>
                        <td className="table-cell"><StatusBadge status={s.status} label={s.status_display} /></td>
                        <td className="table-cell font-mono text-xs">
                          +{s.created_count} / ~{s.updated_count} / !{s.disabled_count}
                        </td>
                        <td className="table-cell text-xs">{s.triggered_by_name}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card p-5 space-y-4">
            <div>
              <h2 className="text-base font-semibold">Mapowania grup AD → role aplikacji</h2>
              <p className="text-xs text-slate-500">
                Członkostwo w wskazanej grupie domenowej automatycznie przypisuje wybraną rolę aplikacyjną podczas synchronizacji AD.
              </p>
            </div>
            <form onSubmit={handleAddMapping} className="grid grid-cols-1 md:grid-cols-3 gap-2">
              <input
                required
                className="input-field font-mono text-xs md:col-span-2"
                placeholder="DN grupy AD, np. CN=eUprawnienia-Audytor,OU=Grupy,DC=kppsp,DC=local"
                value={mappingForm.ad_group_dn}
                onChange={(e) => setMappingForm({ ...mappingForm, ad_group_dn: e.target.value })}
              />
              <div className="flex gap-2">
                <select
                  required
                  className="input-field text-xs flex-1"
                  value={mappingForm.role}
                  onChange={(e) => setMappingForm({ ...mappingForm, role: e.target.value })}
                >
                  <option value="">Wybierz rolę...</option>
                  {roles.map((r) => (
                    <option key={r.id} value={r.id}>{r.name}</option>
                  ))}
                </select>
                <button type="submit" className="btn-primary text-xs shrink-0">
                  Dodaj
                </button>
              </div>
            </form>
            <div className="space-y-2">
              {mappings.length === 0 ? (
                <div className="text-xs text-slate-500">Brak zdefiniowanych mapowań grup AD.</div>
              ) : (
                mappings.map((m) => (
                  <div
                    key={m.id}
                    className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded border border-slate-200 dark:border-slate-700 text-xs"
                  >
                    <div>
                      <span className="font-mono">{m.ad_group_dn}</span>
                      <span className="mx-2 text-slate-400">→</span>
                      <strong>{m.role_name}</strong>
                    </div>
                    <button
                      type="button"
                      onClick={() => handleDeleteMapping(m.id)}
                      className="text-red-600 hover:underline text-xs"
                    >
                      Usuń
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {tab === 'smtp' && (
        <div className="space-y-5 max-w-3xl">
          <div className="card p-5 space-y-4">
            <h2 className="text-base font-semibold">Konfiguracja SMTP</h2>
            {smtpStatus && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                <div><span className="text-slate-500">SMTP aktywne:</span> <strong>{smtpStatus.enabled ? 'Tak' : 'Nie (tryb konsolowy dev)'}</strong></div>
                <div><span className="text-slate-500">Powiadomienia e-mail:</span> <strong>{smtpStatus.notifications_enabled === false ? 'Wyłączone w Ustawieniach' : 'Włączone'}</strong></div>
                <div><span className="text-slate-500">Host / port:</span> <strong className="font-mono">{smtpStatus.host}:{smtpStatus.port}</strong></div>
                <div><span className="text-slate-500">TLS / SSL:</span> <strong>{smtpStatus.use_ssl ? 'SSL' : smtpStatus.use_tls ? 'STARTTLS' : 'Brak'}</strong></div>
                <div><span className="text-slate-500">Nadawca:</span> <strong>{smtpStatus.from_email}</strong></div>
                <div><span className="text-slate-500">Szablon graficzny:</span> <strong>HTML (KP PSP Oświęcim) + tekst</strong></div>
                <div><span className="text-slate-500">Ostrzeżenie o wygaśnięciu:</span> <strong>{smtpStatus.expiring_warning_days ?? 30} dni przed</strong></div>
                <div><span className="text-slate-500">Przypomnienie o przeglądzie:</span> <strong>{smtpStatus.review_reminder_days_before ?? 14} dni przed</strong></div>
              </div>
            )}

            {smtpMsg && (
              <div className={`p-3 rounded-lg text-xs border ${smtpMsg.ok ? 'bg-emerald-50 border-emerald-200 text-emerald-800' : 'bg-red-50 border-red-200 text-red-800'}`}>
                {smtpMsg.text}
              </div>
            )}

            <form onSubmit={handleTestSMTP} className="flex flex-wrap gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
              <input
                type="email"
                className="input-field flex-1 min-w-[220px]"
                placeholder="Adres odbiorcy testowego (domyślnie Twój e-mail)"
                value={smtpRecipient}
                onChange={(e) => setSmtpRecipient(e.target.value)}
              />
              <button disabled={smtpBusy} type="submit" className="btn-primary text-xs">
                Wyślij testowy e-mail (HTML)
              </button>
            </form>
          </div>

          <div className="card p-5 space-y-4">
            <div>
              <h2 className="text-base font-semibold">Przypomnienia o terminach i dostępach</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                System automatycznie wysyła zbiorcze raporty HTML z informacją o wygasających i wygasłych (nieodebranych) dostępach,
                otwartych przeglądach okresowych oraz nieaktywnych kontach posiadających uprawnienia.
                Dla wysyłki automatycznej skonfiguruj cron na serwerze:
              </p>
              <pre className="mt-2 p-2.5 rounded bg-slate-900 text-slate-100 text-[11px] overflow-x-auto">
                30 7 * * * cd /opt/euprawnienia && docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T backend python manage.py send_deadline_reminders
              </pre>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={smtpBusy}
                onClick={() => handleSendReminders(true)}
                className="btn-secondary text-xs"
              >
                Podgląd odbiorców (dry-run)
              </button>
              <button
                type="button"
                disabled={smtpBusy}
                onClick={() => handleSendReminders(false)}
                className="btn-primary text-xs"
              >
                Wyślij przypomnienia teraz
              </button>
            </div>

            {reminderResult && (
              <div className="overflow-x-auto border border-slate-200 dark:border-slate-700 rounded-lg">
                <table className="w-full text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800/70">
                    <tr>
                      <th className="text-left p-2">Odbiorca</th>
                      <th className="text-center p-2">Wygasłe</th>
                      <th className="text-center p-2">Nieaktywne</th>
                      <th className="text-center p-2">Przeglądy</th>
                      <th className="text-center p-2">Wygasające</th>
                    </tr>
                  </thead>
                  <tbody>
                    {reminderResult.recipients.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="p-3 text-center text-slate-500">
                          Brak pozycji wymagających przypomnienia.
                        </td>
                      </tr>
                    ) : (
                      reminderResult.recipients.map((r) => (
                        <tr key={r.email} className="border-t border-slate-100 dark:border-slate-800">
                          <td className="p-2 font-mono">{r.email}</td>
                          <td className="p-2 text-center font-semibold text-red-700">{r.expired}</td>
                          <td className="p-2 text-center font-semibold text-red-700">{r.inactive}</td>
                          <td className="p-2 text-center font-semibold text-amber-700">{r.reviews}</td>
                          <td className="p-2 text-center font-semibold text-slate-700 dark:text-slate-200">{r.expiring}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {tab === 'import' && (
        <div className="space-y-5">
          <div className="card p-5 space-y-4">
            <div>
              <h2 className="text-base font-semibold">Importer XLSX / CSV (z trybem próbnym)</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Obsługuje polskie nagłówki arkusza <code>Ewidencja_uprawnien_KP_PSP.xlsx</code>. Uprawnienia bez udokumentowanej podstawy nadania oznaczane są jako <strong>Do weryfikacji</strong> (bez fikcyjnych zatwierdzeń).
              </p>
            </div>

            {importError && (
              <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-xs text-red-700">{importError}</div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Obszar importu</label>
                <select
                  className="input-field"
                  value={importType}
                  onChange={(e) => setImportType(e.target.value)}
                >
                  <option value="entitlements">Uprawnienia (ewidencja)</option>
                  <option value="users">Osoby</option>
                  <option value="systems">Systemy informatyczne</option>
                  <option value="system_roles">Role systemowe</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Plik XLSX lub CSV</label>
                <input
                  type="file"
                  accept=".xlsx,.csv"
                  className="input-field"
                  onChange={(e) => {
                    setFile(e.target.files?.[0] || null);
                    setImportResult(null);
                  }}
                />
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button disabled={importBusy || !file} onClick={() => handleRunImport(true)} className="btn-navy text-xs">
                Podgląd i walidacja (tryb próbny)
              </button>
              <button
                disabled={importBusy || !file || !importResult || !importResult.dry_run}
                onClick={() => handleRunImport(false)}
                className="btn-primary text-xs"
              >
                Potwierdź i wykonaj import
              </button>
            </div>
          </div>

          {importResult && (
            <div className="card p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <div className="font-semibold">
                  Wynik ({importResult.dry_run ? 'TRYB PRÓBNY – nie zapisano w bazie' : 'IMPORT ZATWIERDZONY'}): {importResult.filename}
                </div>
                <div className="text-xs font-mono">
                  Razem: {importResult.total_rows} | Poprawne: {importResult.valid_rows} | Nowe: {importResult.created_count} | Zakt./dup.: {importResult.updated_count} | Błędy: {importResult.error_count}
                </div>
              </div>

              {importResult.errors.length > 0 && (
                <div className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1 max-h-40 overflow-y-auto">
                  <div className="font-semibold">Raport błędów walidacji:</div>
                  {importResult.errors.map((e, i) => (
                    <div key={i}>Wiersz {e.row}: {e.error}</div>
                  ))}
                </div>
              )}

              {importResult.preview.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead>
                      <tr>
                        {importResult.headers.map((h) => (
                          <th key={h} className="table-head">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {importResult.preview.map((row, idx) => (
                        <tr key={idx}>
                          {importResult.headers.map((h) => (
                            <td key={h} className="table-cell text-xs">{row[h] || '—'}</td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
