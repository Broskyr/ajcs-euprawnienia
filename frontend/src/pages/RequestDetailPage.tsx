import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Download, Edit3, FileText, RotateCcw, Send, Wrench, XCircle } from 'lucide-react';
import { apiRequest } from '../api/client';
import { AccessRequest, PaginatedResponse, RequestItem, SystemCatalog } from '../types';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../context/AuthContext';

export const RequestDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [req, setReq] = useState<AccessRequest | null>(null);
  const [systems, setSystems] = useState<SystemCatalog[]>([]);
  const [loading, setLoading] = useState(true);
  const [actionError, setActionError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');
  const [notesByItem, setNotesByItem] = useState<Record<string, string>>({});
  const [acctByItem, setAcctByItem] = useState<Record<string, string>>({});
  const [reviseOpen, setReviseOpen] = useState(false);
  const [reviseForm, setReviseForm] = useState({
    justification: '',
    change_reason: '',
    items: [] as { system: string; system_role: string; operation_type: string; valid_until: string }[],
  });

  const load = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const data = await apiRequest<AccessRequest>(`/requests/${id}/`);
      setReq(data);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const runAction = async (url: string, body: Record<string, unknown>, okMsg: string) => {
    setActionError('');
    setActionSuccess('');
    try {
      await apiRequest(url, { method: 'POST', body: JSON.stringify(body) });
      setActionSuccess(okMsg);
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Operacja nie powiodła się.');
    }
  };

  const canApproveItem = (it: RequestItem) => {
    if (!user || !req || it.status !== 'PENDING_APPROVAL') return false;
    if (req.requester === user.id || req.subject_user === user.id) return false;
    return user.is_superadmin || user.owned_system_ids.includes(it.system);
  };

  const canFulfillItem = (it: RequestItem) => {
    if (!user || !req) return false;
    if (!['PENDING_FULFILLMENT', 'IN_PROGRESS', 'FULFILLMENT_ISSUE'].includes(it.status)) return false;
    if (req.requester === user.id || req.subject_user === user.id) return false;
    return user.is_superadmin || user.administered_system_ids.includes(it.system);
  };

  if (loading) return <div className="text-sm text-slate-500 py-8">Ładowanie wniosku...</div>;
  if (!req) return <div className="text-sm text-red-600 py-8">Nie znaleziono wniosku.</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button onClick={() => navigate('/requests')} className="btn-secondary text-xs">
          <ArrowLeft className="w-3.5 h-3.5" /> Powrót do listy
        </button>
        <div className="flex flex-wrap gap-2">
          {req.aggregate_status === 'DRAFT' && (req.requester === user?.id || user?.is_superadmin) && (
            <button
              onClick={() => runAction(`/requests/${req.id}/submit/`, {}, 'Wniosek został złożony do akceptacji.')}
              className="btn-primary text-xs"
            >
              <Send className="w-4 h-4" /> Złóż wniosek
            </button>
          )}
          {['RETURNED', 'DRAFT'].includes(req.aggregate_status) && (req.requester === user?.id || user?.is_superadmin) && (
            <button
              onClick={() => {
                apiRequest<PaginatedResponse<SystemCatalog>>('/systems/?is_active=true')
                  .then((r) => setSystems(r.results || []))
                  .catch(() => {});
                const activeItems = (req.items || []).filter((i) => !['CANCELLED', 'REJECTED', 'FULFILLED'].includes(i.status));
                setReviseForm({
                  justification: req.justification || '',
                  change_reason: '',
                  items: (activeItems.length > 0 ? activeItems : req.items || []).map((i) => ({
                    system: i.system,
                    system_role: i.system_role,
                    operation_type: i.operation_type,
                    valid_until: i.valid_until || '',
                  })),
                });
                setReviseOpen(true);
              }}
              className="btn-navy text-xs"
            >
              <Edit3 className="w-4 h-4" /> Popraw i utwórz nową wersję
            </button>
          )}
        </div>
      </div>

      {actionError && (
        <div className="p-3 rounded-lg bg-red-50 dark:bg-red-900/30 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {actionError}
        </div>
      )}
      {actionSuccess && (
        <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-900/30 border border-emerald-200 dark:border-emerald-800 text-sm text-emerald-700 dark:text-emerald-300">
          {actionSuccess}
        </div>
      )}

      {/* Header card */}
      <div className="card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold">{req.request_number}</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              {req.request_type_display} • Wersja v{req.current_version} • Utworzono:{' '}
              {new Date(req.created_at).toLocaleString('pl-PL')}
            </p>
          </div>
          <StatusBadge status={req.aggregate_status} label={req.aggregate_status_display} />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2 border-t border-slate-100 dark:border-slate-800 text-sm">
          <div>
            <div className="text-xs text-slate-500">Wnioskodawca</div>
            <div className="font-medium">{req.requester_name}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Osoba objęta wnioskiem</div>
            <div className="font-medium">{req.subject_user_name}</div>
          </div>
          <div>
            <div className="text-xs text-slate-500">Komórka / stanowisko</div>
            <div className="font-medium">
              {req.org_unit_name} ({req.org_unit_short})
              {req.subject_position ? ` • ${req.subject_position}` : ''}
            </div>
          </div>
        </div>

        <div className="text-sm">
          <div className="text-xs text-slate-500">Uzasadnienie</div>
          <div className="mt-0.5">{req.justification || '—'}</div>
        </div>
      </div>

      {/* Items */}
      <div className="space-y-4">
        <h2 className="text-lg font-semibold">Pozycje wniosku ({req.items?.length || 0})</h2>
        {(req.items || []).map((it) => {
          const note = notesByItem[it.id] || '';
          const acct = acctByItem[it.id] || it.account_identifier || '';
          return (
            <div key={it.id} className="card p-5 space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="font-bold text-base">
                    {it.system_name} <span className="text-slate-400 font-normal">({it.system_code})</span>
                  </div>
                  <div className="text-sm text-slate-600 dark:text-slate-300">
                    Rola: <strong>{it.system_role_name}</strong>
                    {it.is_privileged && (
                      <span className="ml-2 text-xs px-2 py-0.5 rounded bg-red-100 text-red-700">
                        Uprzywilejowana
                      </span>
                    )}
                    {' • '}Operacja: {it.operation_type_display}
                    {' • '}v{it.version_number}
                    {it.valid_until ? ` • do ${it.valid_until}` : ''}
                  </div>
                </div>
                <StatusBadge status={it.status} label={it.status_display} />
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs text-slate-600 dark:text-slate-400">
                <div>
                  Zatwierdzenie:{' '}
                  <strong>{it.approver_name || '—'}</strong>
                  {it.approved_at ? ` (${new Date(it.approved_at).toLocaleString('pl-PL')})` : ''}
                </div>
                <div>
                  Realizacja:{' '}
                  <strong>{it.assigned_admin_name || '—'}</strong>
                  {it.fulfilled_at ? ` (${new Date(it.fulfilled_at).toLocaleString('pl-PL')})` : ''}
                </div>
              </div>

              {/* Actions for Owner */}
              {canApproveItem(it) && (
                <div className="p-4 rounded-lg bg-amber-50/70 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-800 space-y-3">
                  <div className="text-xs font-semibold text-amber-900 dark:text-amber-300">
                    Decyzja właściciela systemu
                  </div>
                  <input
                    type="text"
                    className="input-field"
                    placeholder="Uzasadnienie decyzji (wymagane dla zwrotu i odrzucenia)..."
                    value={note}
                    onChange={(e) => setNotesByItem((p) => ({ ...p, [it.id]: e.target.value }))}
                  />
                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() =>
                        runAction(
                          `/request-items/${it.id}/approve/`,
                          { justification: note },
                          'Pozycja została zatwierdzona i przekazana do realizacji.'
                        )
                      }
                      className="btn-navy text-xs"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Zatwierdź
                    </button>
                    <button
                      onClick={() =>
                        runAction(
                          `/request-items/${it.id}/return-for-revision/`,
                          { justification: note },
                          'Pozycja została zwrócona do poprawy.'
                        )
                      }
                      className="btn-secondary text-xs"
                    >
                      <RotateCcw className="w-3.5 h-3.5" /> Zwróć do poprawy
                    </button>
                    <button
                      onClick={() =>
                        runAction(
                          `/request-items/${it.id}/reject/`,
                          { justification: note },
                          'Pozycja została odrzucona.'
                        )
                      }
                      className="btn-primary text-xs"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Odrzuć
                    </button>
                  </div>
                </div>
              )}

              {/* Actions for System Admin */}
              {canFulfillItem(it) && (
                <div className="p-4 rounded-lg bg-indigo-50/70 dark:bg-indigo-950/20 border border-indigo-200 dark:border-indigo-800 space-y-3">
                  <div className="text-xs font-semibold text-indigo-900 dark:text-indigo-300">
                    Realizacja techniczna przez administratora systemu
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                    <input
                      type="text"
                      className="input-field"
                      placeholder="Identyfikator konta w systemie (np. jan.nowak)"
                      value={acct}
                      onChange={(e) => setAcctByItem((p) => ({ ...p, [it.id]: e.target.value }))}
                    />
                    <input
                      type="text"
                      className="input-field"
                      placeholder="Uwagi techniczne / opis problemu..."
                      value={note}
                      onChange={(e) => setNotesByItem((p) => ({ ...p, [it.id]: e.target.value }))}
                    />
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {it.status === 'PENDING_FULFILLMENT' && (
                      <button
                        onClick={() =>
                          runAction(
                            `/request-items/${it.id}/start/`,
                            { account_identifier: acct, technical_notes: note },
                            'Pozycja przyjęta do realizacji.'
                          )
                        }
                        className="btn-secondary text-xs"
                      >
                        <Wrench className="w-3.5 h-3.5" /> Przyjmij do realizacji
                      </button>
                    )}
                    <button
                      onClick={() =>
                        runAction(
                          `/request-items/${it.id}/complete/`,
                          { account_identifier: acct, technical_notes: note },
                          'Potwierdzono realizację – ewidencja uprawnień została zaktualizowana.'
                        )
                      }
                      className="btn-navy text-xs"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" /> Potwierdź wykonanie
                    </button>
                    <button
                      onClick={() =>
                        runAction(
                          `/request-items/${it.id}/issue/`,
                          { account_identifier: acct, technical_notes: note },
                          'Zgłoszono problem z realizacją.'
                        )
                      }
                      className="btn-primary text-xs"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Zgłoś problem
                    </button>
                  </div>
                </div>
              )}

              {/* Decisions history */}
              {(it.decisions.length > 0 || it.fulfillments.length > 0) && (
                <div className="pt-2 border-t border-slate-100 dark:border-slate-800 space-y-2 text-xs">
                  {it.decisions.map((d) => (
                    <div key={d.id} className="flex flex-wrap gap-2 text-slate-600 dark:text-slate-400">
                      <span className="font-mono">{new Date(d.created_at).toLocaleString('pl-PL')}</span>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">{d.actor_name}</span>
                      <span>({d.actor_role}) → <strong>{d.decision_display}</strong></span>
                      {d.justification && <span>• „{d.justification}”</span>}
                    </div>
                  ))}
                  {it.fulfillments.map((f) => (
                    <div key={f.id} className="flex flex-wrap gap-2 text-slate-600 dark:text-slate-400">
                      <span className="font-mono">{new Date(f.created_at).toLocaleString('pl-PL')}</span>
                      <span className="font-semibold text-slate-800 dark:text-slate-200">{f.admin_name}</span>
                      <span>(Administrator) → <strong>{f.action_display}</strong></span>
                      {f.account_identifier && <span>• konto: {f.account_identifier}</span>}
                      {f.technical_notes && <span>• {f.technical_notes}</span>}
                    </div>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Documents */}
      <div className="card p-5 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <FileText className="w-4 h-4 text-psp-red" />
          Wygenerowane dokumenty PDF ({req.documents?.length || 0})
        </h2>
        {(req.documents || []).length === 0 ? (
          <div className="text-sm text-slate-500">
            Dokument PDF zostanie wygenerowany automatycznie po zakończeniu obiegu wszystkich pozycji wniosku.
          </div>
        ) : (
          <div className="space-y-2">
            {(req.documents || []).map((doc) => (
              <div
                key={doc.id}
                className="p-3 rounded-lg border border-slate-200 dark:border-slate-700 flex flex-wrap items-center justify-between gap-3"
              >
                <div>
                  <div className="font-semibold text-sm">{doc.document_number}</div>
                  <div className="text-xs text-slate-500 font-mono truncate max-w-md">
                    SHA-256: {doc.sha256_hash}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Link
                    to={`/documents?verify=${doc.verification_token}`}
                    className="btn-secondary text-xs"
                  >
                    Weryfikuj QR
                  </Link>
                  <a
                    href={`/api/v1/documents/${doc.id}/download/`}
                    className="btn-primary text-xs"
                  >
                    <Download className="w-3.5 h-3.5" /> Pobierz PDF
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {reviseOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              await runAction(
                `/requests/${req.id}/revise/`,
                {
                  justification: reviseForm.justification,
                  change_reason: reviseForm.change_reason || 'Korekta wniosku zwróconego do poprawy',
                  items: reviseForm.items.map((it) => ({
                    system: it.system,
                    system_role: it.system_role,
                    operation_type: it.operation_type,
                    valid_until: it.valid_until || null,
                  })),
                },
                'Utworzono nową wersję wniosku i przekazano do ponownej akceptacji.'
              );
              setReviseOpen(false);
            }}
            className="card max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 space-y-4"
          >
            <h2 className="text-lg font-bold">Korekta wniosku {req.request_number} (nowa wersja v{req.current_version + 1})</h2>
            <div>
              <label className="block text-xs font-semibold mb-1">Powód zmiany *</label>
              <input
                required
                className="input-field"
                placeholder="np. Uzupełniono datę ważności zgodnie z uwagą właściciela"
                value={reviseForm.change_reason}
                onChange={(e) => setReviseForm({ ...reviseForm, change_reason: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Uzasadnienie *</label>
              <textarea
                required
                rows={2}
                className="input-field"
                value={reviseForm.justification}
                onChange={(e) => setReviseForm({ ...reviseForm, justification: e.target.value })}
              />
            </div>
            <div className="space-y-2">
              <div className="text-xs font-semibold">Pozycje nowej wersji</div>
              {reviseForm.items.map((it, idx) => {
                const roles = systems.find((s) => s.id === it.system)?.roles || [];
                return (
                  <div key={idx} className="grid grid-cols-1 sm:grid-cols-3 gap-2 p-3 rounded border border-slate-200 dark:border-slate-700">
                    <select
                      required
                      className="input-field text-xs"
                      value={it.system}
                      onChange={(e) =>
                        setReviseForm((p) => ({
                          ...p,
                          items: p.items.map((x, i) => (i === idx ? { ...x, system: e.target.value, system_role: '' } : x)),
                        }))
                      }
                    >
                      <option value="">System...</option>
                      {systems.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                    </select>
                    <select
                      required
                      className="input-field text-xs"
                      value={it.system_role}
                      onChange={(e) =>
                        setReviseForm((p) => ({
                          ...p,
                          items: p.items.map((x, i) => (i === idx ? { ...x, system_role: e.target.value } : x)),
                        }))
                      }
                    >
                      <option value="">Rola...</option>
                      {roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
                    </select>
                    <input
                      type="date"
                      className="input-field text-xs"
                      value={it.valid_until}
                      onChange={(e) =>
                        setReviseForm((p) => ({
                          ...p,
                          items: p.items.map((x, i) => (i === idx ? { ...x, valid_until: e.target.value } : x)),
                        }))
                      }
                    />
                  </div>
                );
              })}
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setReviseOpen(false)} className="btn-secondary text-xs">Anuluj</button>
              <button type="submit" className="btn-primary text-xs">Zapisz nową wersję</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};
