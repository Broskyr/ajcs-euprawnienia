#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# eUprawnienia – Odtwarzanie z kopii zapasowej (PostgreSQL + dokumenty PDF)
#
# Użycie:
#   ./scripts/restore.sh /sciezka/do/backups/euprawnienia_YYYYMMDD_HHMMSS --confirm
#   ./scripts/restore.sh /sciezka/do/backups/euprawnienia_YYYYMMDD_HHMMSS --confirm --with-config
# =============================================================================

if [[ $# -lt 2 || "${2}" != "--confirm" ]]; then
  echo "Użycie: $0 <katalog_kopii> --confirm [--with-config]"
  echo "UWAGA: Odtwarzanie nadpisze aktualną bazę danych oraz pliki PDF!"
  exit 1
fi

BACKUP_DIR="$(cd "${1}" && pwd)"
RESTORE_CONFIG=false
if [[ "${3:-}" == "--with-config" ]]; then
  RESTORE_CONFIG=true
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

BACKUP_CONFIG="${BACKUP_CONFIG:-${SCRIPT_DIR}/backup.env}"
if [[ -f "${BACKUP_CONFIG}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${BACKUP_CONFIG}"
  set +a
fi

COMPOSE_FILE="${COMPOSE_FILE:-${PROJECT_DIR}/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-${PROJECT_DIR}/.env.prod}"
BACKUP_ENCRYPTION_PASSPHRASE_FILE="${BACKUP_ENCRYPTION_PASSPHRASE_FILE:-}"

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] [restore] $*"
}

fail() {
  log "BŁĄD: $*"
  exit 1
}

[[ -f "${BACKUP_DIR}/SHA256SUMS" ]] || fail "Brak pliku SHA256SUMS w ${BACKUP_DIR}."

log "Weryfikacja sum kontrolnych SHA-256..."
(
  cd "${BACKUP_DIR}"
  sha256sum -c SHA256SUMS
)

# Opcjonalne odtworzenie konfiguracji (przed ładowaniem .env.prod!)
if [[ "${RESTORE_CONFIG}" == "true" ]]; then
  CFG_PLAIN="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'config_*.tar.gz' | head -n 1 || true)"
  CFG_GPG="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'config_*.tar.gz.gpg' | head -n 1 || true)"
  if [[ -n "${CFG_PLAIN}" ]]; then
    log "Odtwarzanie plików konfiguracyjnych z ${CFG_PLAIN}..."
    tar -xzf "${CFG_PLAIN}" -C "${PROJECT_DIR}"
    chmod 600 "${PROJECT_DIR}/.env.prod" 2>/dev/null || true
  elif [[ -n "${CFG_GPG}" ]]; then
    log "Deszyfrowanie i odtwarzanie plików konfiguracyjnych z ${CFG_GPG}..."
    TMP_CFG="$(mktemp)"
    trap 'rm -f "${TMP_CFG}"' EXIT
    if [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" && -f "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" ]]; then
      gpg --batch --yes --decrypt --passphrase-file "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" \
        -o "${TMP_CFG}" "${CFG_GPG}"
    else
      gpg --decrypt -o "${TMP_CFG}" "${CFG_GPG}"
    fi
    tar -xzf "${TMP_CFG}" -C "${PROJECT_DIR}"
    rm -f "${TMP_CFG}"
    chmod 600 "${PROJECT_DIR}/.env.prod" 2>/dev/null || true
  else
    log "Brak archiwum config_*.tar.gz(.gpg) w kopii – pominięto."
  fi
fi

[[ -f "${ENV_FILE}" ]] || fail "Nie znaleziono pliku ${ENV_FILE}. Użyj --with-config lub odtwórz go ręcznie."

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

DB_USER="${POSTGRES_USER:-euprawnienia}"
DB_NAME="${POSTGRES_DB:-euprawnienia}"
DUMP_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'postgres_*.dump' | head -n 1 || true)"
MEDIA_FILE="$(find "${BACKUP_DIR}" -maxdepth 1 -name 'documents_*.tar.gz' | head -n 1 || true)"

[[ -n "${DUMP_FILE}" && -s "${DUMP_FILE}" ]] || fail "Brak poprawnego pliku zrzutu bazy danych postgres_*.dump."
[[ -n "${MEDIA_FILE}" && -s "${MEDIA_FILE}" ]] || fail "Brak poprawnego archiwum dokumentów documents_*.tar.gz."

DC=(docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}")

log "Zatrzymywanie backendu i nginx na czas odtwarzania..."
"${DC[@]}" stop backend nginx || true

log "Upewnianie się, że baza danych działa..."
"${DC[@]}" up -d db
for _ in $(seq 1 30); do
  if "${DC[@]}" exec -T db pg_isready -U "${DB_USER}" -d "${DB_NAME}" > /dev/null 2>&1; then
    break
  fi
  sleep 2
done

log "Rozłączanie aktywnych sesji PostgreSQL..."
"${DC[@]}" exec -T db psql -U "${DB_USER}" -d postgres -v ON_ERROR_STOP=1 -c \
  "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${DB_NAME}' AND pid <> pg_backend_pid();" \
  > /dev/null || true

log "Odtwarzanie bazy danych PostgreSQL (${DB_NAME})..."
"${DC[@]}" exec -T db \
  pg_restore -U "${DB_USER}" -d "${DB_NAME}" --clean --if-exists --no-owner --no-acl --single-transaction --exit-on-error \
  < "${DUMP_FILE}"

log "Odtwarzanie dokumentów PDF (/app/media)..."
"${DC[@]}" run --rm --no-deps -T backend \
  sh -c "mkdir -p /app/media && rm -rf /app/media/* && tar -xzf - -C /app" \
  < "${MEDIA_FILE}"

log "Ponowne uruchamianie wszystkich usług..."
"${DC[@]}" up -d

log "Odtwarzanie zakończone pomyślnie."
log "Sprawdź stan usług: docker compose -f ${COMPOSE_FILE} --env-file ${ENV_FILE} ps"
log "Zweryfikuj integralność dziennika audytowego w panelu (/audit-logs) lub przez /api/v1/audit-events/verify/."
