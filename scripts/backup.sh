#!/usr/bin/env bash
set -euo pipefail

# =============================================================================
# eUprawnienia – Kompleksowa kopia zapasowa (KP PSP Oświęcim)
# Zakres:
#   1. Baza danych PostgreSQL (pg_dump -Fc)
#   2. Wolumen dokumentów PDF (/app/media)
#   3. Konfiguracja i certyfikaty (docker-compose.prod.yml, nginx/, certs/, .env.prod)
#   4. Manifest metadanych + sumy kontrolne SHA-256 + weryfikacja archiwów
#
# Użycie:
#   ./scripts/backup.sh [/sciezka/na/nas/euprawnienia-backups]
#
# Opcjonalny plik konfiguracyjny: scripts/backup.env (na bazie scripts/backup.env.example)
# =============================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Załaduj opcjonalną konfigurację backupu
BACKUP_CONFIG="${BACKUP_CONFIG:-${SCRIPT_DIR}/backup.env}"
if [[ -f "${BACKUP_CONFIG}" ]]; then
  set -a
  # shellcheck disable=SC1090
  source "${BACKUP_CONFIG}"
  set +a
fi

COMPOSE_FILE="${COMPOSE_FILE:-${PROJECT_DIR}/docker-compose.prod.yml}"
ENV_FILE="${ENV_FILE:-${PROJECT_DIR}/.env.prod}"
BACKUP_ROOT="${1:-${BACKUP_ROOT:-${PROJECT_DIR}/backups}}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
INCLUDE_CONFIG="${INCLUDE_CONFIG:-true}"
BACKUP_GPG_RECIPIENT="${BACKUP_GPG_RECIPIENT:-}"
BACKUP_ENCRYPTION_PASSPHRASE_FILE="${BACKUP_ENCRYPTION_PASSPHRASE_FILE:-}"
BACKUP_LOG_FILE="${BACKUP_LOG_FILE:-}"
LOCK_FILE="${LOCK_FILE:-/tmp/euprawnienia-backup.lock}"
MIN_FREE_MB="${MIN_FREE_MB:-1024}"
RSYNC_TARGET="${RSYNC_TARGET:-}"

TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
TARGET_DIR="${BACKUP_ROOT}/euprawnienia_${TIMESTAMP}"
START_EPOCH="$(date +%s)"

log() {
  local line="[$(date '+%Y-%m-%d %H:%M:%S')] [backup] $*"
  echo "${line}"
  if [[ -n "${BACKUP_LOG_FILE}" ]]; then
    echo "${line}" >> "${BACKUP_LOG_FILE}" 2>/dev/null || true
  fi
}

fail() {
  log "BŁĄD: $*"
  exit 1
}

# Blokada przed równoległym uruchomieniem z crona
exec 9>"${LOCK_FILE}"
if ! flock -n 9; then
  fail "Inna kopia zapasowa jest już w trakcie wykonywania (${LOCK_FILE})."
fi

# Czyszczenie niekompletnego katalogu w razie błędu
cleanup_on_error() {
  local exit_code=$?
  if [[ ${exit_code} -ne 0 && -d "${TARGET_DIR}" ]]; then
    log "Usuwanie niekompletnego katalogu kopii: ${TARGET_DIR}"
    rm -rf "${TARGET_DIR}"
  fi
}
trap cleanup_on_error EXIT

# Walidacja plików
[[ -f "${COMPOSE_FILE}" ]] || fail "Nie znaleziono pliku Compose: ${COMPOSE_FILE}"
[[ -f "${ENV_FILE}" ]] || fail "Nie znaleziono pliku środowiskowego: ${ENV_FILE}"

# Załaduj POSTGRES_USER / POSTGRES_DB z .env.prod
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

DB_USER="${POSTGRES_USER:-euprawnienia}"
DB_NAME="${POSTGRES_DB:-euprawnienia}"

# Przygotowanie katalogu docelowego z restrykcyjnymi uprawnieniami
umask 077
mkdir -p "${BACKUP_ROOT}"
chmod 700 "${BACKUP_ROOT}" 2>/dev/null || true

# Sprawdzenie wolnego miejsca na dysku
AVAIL_MB="$(df -Pm "${BACKUP_ROOT}" | awk 'NR==2 {print $4}')"
if [[ -n "${AVAIL_MB}" && "${AVAIL_MB}" -lt "${MIN_FREE_MB}" ]]; then
  fail "Za mało wolnego miejsca w ${BACKUP_ROOT}: ${AVAIL_MB} MB (minimum: ${MIN_FREE_MB} MB)."
fi

mkdir -p "${TARGET_DIR}"
chmod 700 "${TARGET_DIR}" 2>/dev/null || true

DC=(docker compose -f "${COMPOSE_FILE}" --env-file "${ENV_FILE}")

log "Rozpoczęcie kopii zapasowej → ${TARGET_DIR}"

# Sprawdzenie, czy kontenery db i backend działają
"${DC[@]}" ps --status running --services | grep -qx "db" || fail "Kontener 'db' nie jest uruchomiony."
"${DC[@]}" ps --status running --services | grep -qx "backend" || fail "Kontener 'backend' nie jest uruchomiony."

# 1. Zrzut bazy danych PostgreSQL (custom format -Fc)
DUMP_FILE="${TARGET_DIR}/postgres_${TIMESTAMP}.dump"
log "1/4 Zrzut bazy danych PostgreSQL (${DB_NAME})..."
"${DC[@]}" exec -T db pg_dump -U "${DB_USER}" -d "${DB_NAME}" -Fc --no-owner --no-acl > "${DUMP_FILE}"
[[ -s "${DUMP_FILE}" ]] || fail "Plik zrzutu bazy danych jest pusty!"

# Szybka weryfikacja struktury zrzutu
"${DC[@]}" exec -T db pg_restore --list < "${DUMP_FILE}" > /dev/null || fail "Weryfikacja zrzutu PostgreSQL nie powiodła się!"
log "    OK ($(du -h "${DUMP_FILE}" | awk '{print $1}'))"

# 2. Pakowanie wolumenu dokumentów PDF (/app/media)
MEDIA_FILE="${TARGET_DIR}/documents_${TIMESTAMP}.tar.gz"
log "2/4 Pakowanie wolumenu dokumentów PDF (/app/media)..."
"${DC[@]}" exec -T backend tar -czf - -C /app media > "${MEDIA_FILE}"
[[ -s "${MEDIA_FILE}" ]] || fail "Archiwum dokumentów PDF jest puste!"
tar -tzf "${MEDIA_FILE}" > /dev/null || fail "Weryfikacja archiwum dokumentów PDF nie powiodła się!"
log "    OK ($(du -h "${MEDIA_FILE}" | awk '{print $1}'))"

# 3. Pakowanie konfiguracji i certyfikatów (z ograniczonymi uprawnieniami!)
CONFIG_BASENAME=""
if [[ "${INCLUDE_CONFIG}" == "true" ]]; then
  log "3/4 Pakowanie konfiguracji i certyfikatów..."
  CONFIG_PATHS=()
  for rel in ".env.prod" "docker-compose.prod.yml" "nginx/nginx.prod.conf" "nginx/certs" "certs"; do
    if [[ -e "${PROJECT_DIR}/${rel}" ]]; then
      CONFIG_PATHS+=("${rel}")
    fi
  done

  if [[ ${#CONFIG_PATHS[@]} -gt 0 ]]; then
    RAW_CONFIG="${TARGET_DIR}/config_${TIMESTAMP}.tar.gz"
    tar -czf "${RAW_CONFIG}" -C "${PROJECT_DIR}" "${CONFIG_PATHS[@]}"
    tar -tzf "${RAW_CONFIG}" > /dev/null || fail "Weryfikacja archiwum konfiguracji nie powiodła się!"

    # Opcjonalne szyfrowanie GPG dla archiwum z .env.prod i kluczami prywatnymi
    if [[ -n "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" && -f "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" ]]; then
      log "    Szyfrowanie archiwum konfiguracji (GPG AES-256)..."
      gpg --batch --yes --symmetric --cipher-algo AES256 \
        --passphrase-file "${BACKUP_ENCRYPTION_PASSPHRASE_FILE}" \
        -o "${RAW_CONFIG}.gpg" "${RAW_CONFIG}"
      rm -f "${RAW_CONFIG}"
      CONFIG_BASENAME="config_${TIMESTAMP}.tar.gz.gpg"
    elif [[ -n "${BACKUP_GPG_RECIPIENT}" ]]; then
      log "    Szyfrowanie archiwum konfiguracji dla ${BACKUP_GPG_RECIPIENT}..."
      gpg --batch --yes --encrypt --recipient "${BACKUP_GPG_RECIPIENT}" \
        -o "${RAW_CONFIG}.gpg" "${RAW_CONFIG}"
      rm -f "${RAW_CONFIG}"
      CONFIG_BASENAME="config_${TIMESTAMP}.tar.gz.gpg"
    else
      chmod 600 "${RAW_CONFIG}"
      CONFIG_BASENAME="config_${TIMESTAMP}.tar.gz"
    fi
    log "    OK (${CONFIG_BASENAME}, $(du -h "${TARGET_DIR}/${CONFIG_BASENAME}" | awk '{print $1}'))"
  else
    log "    Pominięto (brak plików konfiguracyjnych)."
  fi
else
  log "3/4 Pominięto konfigurację (INCLUDE_CONFIG=false)."
fi

# 4. Manifest i sumy kontrolne SHA-256
log "4/4 Generowanie manifestu i sum kontrolnych SHA-256..."
GIT_COMMIT="$(git -C "${PROJECT_DIR}" rev-parse --short HEAD 2>/dev/null || echo "unknown")"
GIT_BRANCH="$(git -C "${PROJECT_DIR}" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")"
DURATION_SEC="$(( $(date +%s) - START_EPOCH ))"

cat > "${TARGET_DIR}/MANIFEST.txt" <<EOF
app=eUprawnienia
org=KP PSP Oswiecim
timestamp=${TIMESTAMP}
created_at=$(date -Is)
host=$(hostname -f 2>/dev/null || hostname)
db_name=${DB_NAME}
db_user=${DB_USER}
git_branch=${GIT_BRANCH}
git_commit=${GIT_COMMIT}
include_config=${INCLUDE_CONFIG}
config_file=${CONFIG_BASENAME}
duration_seconds=${DURATION_SEC}
EOF

(
  cd "${TARGET_DIR}"
  SUM_FILES=("postgres_${TIMESTAMP}.dump" "documents_${TIMESTAMP}.tar.gz")
  if [[ -n "${CONFIG_BASENAME}" ]]; then
    SUM_FILES+=("${CONFIG_BASENAME}")
  fi
  SUM_FILES+=("MANIFEST.txt")
  sha256sum "${SUM_FILES[@]}" > SHA256SUMS
)

chmod 600 "${TARGET_DIR}"/*

# Opcjonalna synchronizacja na zdalny NAS przez rsync (jeśli ustawiono RSYNC_TARGET)
if [[ -n "${RSYNC_TARGET}" ]]; then
  log "Synchronizacja kopii na zdalny udział: ${RSYNC_TARGET}"
  rsync -a --chmod=Du=rwx,Dg=,Do=,Fu=rw,Fg=,Fo= "${TARGET_DIR}/" "${RSYNC_TARGET}/euprawnienia_${TIMESTAMP}/"
fi

# Retencja – usuwanie kopii starszych niż RETENTION_DAYS
if [[ "${RETENTION_DAYS}" -gt 0 ]]; then
  log "Usuwanie kopii starszych niż ${RETENTION_DAYS} dni z ${BACKUP_ROOT}..."
  find "${BACKUP_ROOT}" -maxdepth 1 -type d -name "euprawnienia_*" -mtime "+${RETENTION_DAYS}" -exec rm -rf {} +
fi

TOTAL_SIZE="$(du -sh "${TARGET_DIR}" | awk '{print $1}')"
log "Zakończono pomyślnie: ${TARGET_DIR} (rozmiar: ${TOTAL_SIZE}, czas: ${DURATION_SEC}s)"
