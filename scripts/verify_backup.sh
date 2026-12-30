#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# eUprawnienia – Weryfikacja integralności kopii zapasowej (bez zmian w bazie)
# Użycie: ./scripts/verify_backup.sh /sciezka/do/backups/euprawnienia_YYYYMMDD_HHMMSS
# =============================================================================

if [[ $# -lt 1 ]]; then
  echo "Użycie: $0 <katalog_kopii>"
  exit 1
fi

BACKUP_DIR="$(cd "${1}" && pwd)"
echo "[verify] Sprawdzanie kopii: ${BACKUP_DIR}"

[[ -f "${BACKUP_DIR}/SHA256SUMS" ]] || { echo "[verify] BŁĄD: Brak pliku SHA256SUMS."; exit 1; }

echo "[verify] 1/3 Weryfikacja sum kontrolnych SHA-256..."
(
  cd "${BACKUP_DIR}"
  sha256sum -c SHA256SUMS
)

DUMP_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'postgres_*.dump' | head -n 1 || true)"
MEDIA_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'documents_*.tar.gz' | head -n 1 || true)"

echo "[verify] 2/3 Weryfikacja archiwum dokumentów PDF..."
[[ -n "${MEDIA_FILE}" && -s "${MEDIA_FILE}" ]] || { echo "[verify] BŁĄD: Brak lub puste archiwum dokumentów."; exit 1; }
tar -tzf "${MEDIA_FILE}" > /dev/null
echo "[verify]     OK ($(tar -tzf "${MEDIA_FILE}" | wc -l) wpisów)"

echo "[verify] 3/3 Sprawdzenie zrzutu PostgreSQL..."
[[ -n "${DUMP_FILE}" && -s "${DUMP_FILE}" ]] || { echo "[verify] BŁĄD: Brak lub pusty plik postgres_*.dump."; exit 1; }
if command -v pg_restore > /dev/null 2>&1; then
  pg_restore --list "${DUMP_FILE}" > /dev/null
  echo "[verify]     OK (zweryfikowano lokalnym pg_restore)"
else
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
  if [[ -f "${PROJECT_DIR}/docker-compose.prod.yml" && -f "${PROJECT_DIR}/.env.prod" ]]; then
    docker compose -f "${PROJECT_DIR}/docker-compose.prod.yml" --env-file "${PROJECT_DIR}/.env.prod" \
      exec -T db pg_restore --list < "${DUMP_FILE}" > /dev/null
    echo "[verify]     OK (zweryfikowano przez kontener db)"
  else
    echo "[verify]     UWAGA: Brak lokalnego pg_restore – sprawdzono wyłącznie SHA-256 i rozmiar."
  fi
fi

if [[ -f "${BACKUP_DIR}/MANIFEST.txt" ]]; then
  echo "--- MANIFEST ---"
  cat "${BACKUP_DIR}/MANIFEST.txt"
fi

echo "[verify] Kopia zapasowa jest spójna i gotowa do użycia."
