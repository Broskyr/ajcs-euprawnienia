import React, { useEffect, useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Download, ShieldAlert } from 'lucide-react';
import { apiRequest } from '../api/client';
import { DocumentItem, PaginatedResponse } from '../types';

interface VerifyResult {
  valid: boolean;
  document_number?: string;
  request_number?: string;
  version_number?: number;
  sha256_hash?: string;
  hash_matches?: boolean;
  file_exists?: boolean;
  detail?: string;
}

export const DocumentsPage: React.FC = () => {
  const { token: paramToken } = useParams<{ token?: string }>();
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<DocumentItem[]>([]);
  const [verifyToken, setVerifyToken] = useState(paramToken || searchParams.get('verify') || '');
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<PaginatedResponse<DocumentItem>>('/documents/')
      .then((res) => setItems(res.results || []))
      .finally(() => setLoading(false));
  }, []);

  const runVerify = async (token: string) => {
    if (!token.trim()) return;
    try {
      const res = await apiRequest<VerifyResult>(`/documents/verify/${token.trim()}/`);
      setVerifyResult(res);
    } catch (err) {
      setVerifyResult({
        valid: false,
        detail: err instanceof Error ? err.message : 'Nie udało się zweryfikować dokumentu.',
      });
    }
  };

  useEffect(() => {
    const initial = paramToken || searchParams.get('verify');
    if (initial) {
      setVerifyToken(initial);
      runVerify(initial);
    }
  }, [paramToken, searchParams]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold">Dokumenty PDF</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Niezmienne karty obiegu wniosków z sumą kontrolną SHA-256 i kodem QR (bez danych osobowych).
        </p>
      </div>

      {/* QR verification box */}
      <div className="card p-4 space-y-3">
        <div className="text-sm font-semibold">Weryfikacja integralności dokumentu (token QR)</div>
        <div className="flex flex-wrap gap-2">
          <input
            type="text"
            className="input-field flex-1 min-w-[260px] font-mono text-xs"
            placeholder="Wklej identyfikator weryfikacyjny (UUID) z kodu QR..."
            value={verifyToken}
            onChange={(e) => setVerifyToken(e.target.value)}
          />
          <button onClick={() => runVerify(verifyToken)} className="btn-navy text-xs">
            Zweryfikuj dokument
          </button>
        </div>
        {verifyResult && (
          <div
            className={`p-3 rounded-lg text-xs border flex items-start gap-2 ${
              verifyResult.valid
                ? 'bg-emerald-50 border-emerald-200 text-emerald-800 dark:bg-emerald-950/30 dark:border-emerald-800 dark:text-emerald-300'
                : 'bg-red-50 border-red-200 text-red-800 dark:bg-red-950/30 dark:border-red-800 dark:text-red-300'
            }`}
          >
            {verifyResult.valid ? (
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            ) : (
              <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
            )}
            <div>
              {verifyResult.valid ? (
                <>
                  <div className="font-semibold">Dokument autentyczny – suma kontrolna SHA-256 zgodna.</div>
                  <div className="mt-0.5">
                    {verifyResult.document_number} (wniosek {verifyResult.request_number}, v{verifyResult.version_number})
                  </div>
                </>
              ) : (
                <div className="font-semibold">{verifyResult.detail || 'Weryfikacja nie powiodła się.'}</div>
              )}
            </div>
          </div>
        )}
      </div>

      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="table-head">Numer dokumentu</th>
                <th className="table-head">Wniosek</th>
                <th className="table-head">Osoba</th>
                <th className="table-head">Wersja</th>
                <th className="table-head">SHA-256</th>
                <th className="table-head">Data wygenerowania</th>
                <th className="table-head">Pobierz</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Ładowanie...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="table-cell text-center text-slate-500">Brak wygenerowanych dokumentów.</td></tr>
              ) : (
                items.map((doc) => (
                  <tr key={doc.id}>
                    <td className="table-cell font-semibold">{doc.document_number}</td>
                    <td className="table-cell">{doc.request_number}</td>
                    <td className="table-cell">{doc.subject_name}</td>
                    <td className="table-cell">v{doc.version_number}</td>
                    <td className="table-cell font-mono text-[11px] text-slate-500">
                      {doc.sha256_hash.slice(0, 16)}…
                    </td>
                    <td className="table-cell whitespace-nowrap text-xs text-slate-500">
                      {new Date(doc.generated_at).toLocaleString('pl-PL')}
                    </td>
                    <td className="table-cell">
                      <a href={`/api/v1/documents/${doc.id}/download/`} className="btn-primary text-xs">
                        <Download className="w-3.5 h-3.5" /> PDF
                      </a>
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
