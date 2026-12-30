#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# eUprawnienia – Kopia zapasowa PostgreSQL + wolumen dokumentów PDF
# Użycie: ./scripts/backup.sh [/sciezka/na/nas/backups]
# =============================================================================

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-.env.prod}"
BACKUP_ROOT="${1:-./backups}"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
TARGET_DIR="${BACKUP_ROOT}/euprawnienia_${TIMESTAMP}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"

mkdir -p "${TARGET_DIR}"

# Załaduj nazwę użytkownika i bazy z .env.prod jeśli istnieje
if [[ -f "${ENV_FILE}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${ENV_FILE}"
  set +a
fi

DB_USER="${POSTGRES_USER:-euprawnienia}"
DB_NAME="${POSTGRES_DB:-euprawnienia}"

echo "[backup] Tworzenie zrzutu bazy danych PostgreSQL (${DB_NAME})..."
docker compose -f "${COMPOSE_FILE}" exec -T db \
  pg_dump -U "${DB_USER}" -d "${DB_NAME}" -Fc \
  > "${TARGET_DIR}/postgres_${TIMESTAMP}.dump"

echo "[backup] Pakowanie wolumenu dokumentów PDF (/app/media)..."
docker compose -f "${COMPOSE_FILE}" exec -T backend \
  tar -czf - -C /app media \
  > "${TARGET_DIR}/documents_${TIMESTAMP}.tar.gz"

echo "[backup] Generowanie sum kontrolnych SHA-256..."
(
  cd "${TARGET_DIR}"
  sha256sum "postgres_${TIMESTAMP}.dump" "documents_${TIMESTAMP}.tar.gz" > SHA256SUMS
)

echo "[backup] Usuwanie lokalnych kopii starszych niż ${RETENTION_DAYS} dni..."
find "${BACKUP_ROOT}" -maxdepth 1 -type d -name "euprawnienia_*" -mtime "+${RETENTION_DAYS}" -exec rm -rf {} +

echo "[backup] Zakończono pomyślnie: ${TARGET_DIR}"
