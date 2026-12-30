#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# eUprawnienia – Odtwarzanie z kopii zapasowej (PostgreSQL + dokumenty PDF)
# Użycie: ./scripts/restore.sh /sciezka/do/backups/euprawnienia_YYYYMMDD_HHMMSS --confirm
# =============================================================================

if [[ $# -lt 2 || "${2}" != "--confirm" ]]; then
  echo "Użycie: $0 <katalog_kopii> --confirm"
  echo "UWAGA: Odtwarzanie nadpisze aktualną bazę danych oraz pliki PDF!"
  exit 1
fi

BACKUP_DIR="${1}"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env.prod}"

if [[ ! -f "${BACKUP_DIR}/SHA256SUMS" ]]; then
  echo "[restore] Brak pliku SHA256SUMS w ${BACKUP_DIR}."
  exit 1
fi

echo "[restore] Weryfikacja sum kontrolnych SHA-256..."
(
  cd "${BACKUP_DIR}"
  sha256sum -c SHA256SUMS
)

if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

DB_USER="${POSTGRES_USER:-euprawnienia}"
DB_NAME="${POSTGRES_DB:-euprawnienia}"
DUMP_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'postgres_*.dump' | head -n 1)"
MEDIA_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'documents_*.tar.gz' | head -n 1)"

echo "[restore] Zatrzymywanie backendu na czas odtwarzania..."
docker compose -f "${COMPOSE_FILE}" stop backend nginx

echo "[restore] Odtwarzanie bazy danych PostgreSQL (${DB_NAME})..."
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_restore -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists --no-owner \
  < "${DUMP_FILE}"

echo "[restore] Odtwarzanie dokumentów PDF (/app/media)..."
docker compose -f "${COMPOSE_FILE}" run --rm -T backend \
  sh -c "rm -rf /app/media/* && tar -xzf - -C /app" \
  < "${MEDIA_FILE}"

echo "[restore] Ponowne uruchamianie usług..."
docker compose -f "${COMPOSE_FILE}" up -d

echo "[restore] Odtwarzanie zakończone pomyślnie. Zweryfikuj logi oraz /api/v1/audit-events/verify/."
