# Instrukcja wdrożenia produkcyjnego – `kp-oswiecim-docker`

> [!IMPORTANT]
> Nie wykonano żadnych zmian ani wdrożeń na serwerze produkcyjnym `kp-oswiecim-docker`. Poniższa procedura służy wyłącznie do kontrolowanego wdrożenia po odrębnej akceptacji użytkownika.

## 1. Wymagania wstępne

- System: Ubuntu Server z zainstalowanym Docker Engine i Docker Compose v2 (zarządzanie opcjonalnie przez Portainer CE).
- Docelowy adres aplikacji: `https://euprawnienia-oswiecim.malopolskie.straz.gov.pl` (dostęp wyłącznie w sieci służbowej KP PSP Oświęcim).
- Certyfikaty wewnętrzne TLS umieszczone w `./nginx/certs/`:
  - `fullchain.pem`
  - `privkey.pem` (uprawnienia `chmod 600`)
- Opcjonalny certyfikat główny CA kontrolera domeny (LDAPS) w `./certs/ad-ca.crt`.
- Skonfigurowany punkt montowania lub mechanizm synchronizacji kopii zapasowych na NAS.

## 2. Pierwsze wdrożenie

```bash
# 1. Klonowanie repozytorium
git clone https://github.com/Broskyr/ajcs-euprawnienia.git /opt/euprawnienia
cd /opt/euprawnienia

# 2. Konfiguracja środowiska produkcyjnego
cp .env.prod.example .env.prod
chmod 600 .env.prod
# Uzupełnij sekrety w .env.prod: DJANGO_SECRET_KEY, POSTGRES_PASSWORD,
# EMERGENCY_ADMIN_PASSWORD, AD_*, EMAIL_*

# 3. Utworzenie katalogów na certyfikaty
mkdir -p nginx/certs certs
# Wgraj nginx/certs/fullchain.pem, nginx/certs/privkey.pem oraz opcjonalnie certs/ad-ca.crt

# 4. Walidacja konfiguracji
docker compose -f docker-compose.prod.yml --env-file .env.prod config --quiet

# 5. Budowa i uruchomienie
docker compose -f docker-compose.prod.yml --env-file .env.prod up --build -d

# 6. Weryfikacja stanu usług
docker compose -f docker-compose.prod.yml ps
curl -k https://localhost/api/v1/health/
```

> [!WARNING]
> W środowisku produkcyjnym (`ENVIRONMENT=production`) backend posiada twardą blokadę uruchamiania z `DEMO_MODE=true`. Dane demonstracyjne **nigdy** nie są ładowane w produkcji.

## 3. Wdrożenie przez Portainer CE

1. W Portainer CE przejdź do **Stacks → Add stack**.
2. Wybierz **Repository** lub wklej zawartość `docker-compose.prod.yml`.
3. Załaduj zmienne środowiskowe z `.env.prod` (nigdy nie zapisuj ich w repozytorium Git).
4. Przed uruchomieniem upewnij się, że katalogi `./nginx/certs` i `./certs` istnieją na hoście.

## 4. Kopie zapasowe i odtwarzanie (NAS)

Skrypty znajdują się w katalogu `scripts/`:
- `backup.sh` – kopia PostgreSQL (`pg_dump -Fc`), dokumentów PDF (`/app/media`), konfiguracji i certyfikatów (`.env.prod`, `docker-compose.prod.yml`, `nginx/`, `certs/`), `MANIFEST.txt`, `SHA256SUMS`, blokada `flock`, sprawdzanie wolnego miejsca, opcjonalne szyfrowanie GPG AES-256 i `rsync`.
- `verify_backup.sh` – bezpieczna weryfikacja sum kontrolnych SHA-256, archiwum PDF oraz struktury zrzutu PostgreSQL (bez ingerencji w działający system).
- `restore.sh` – odtwarzanie z obowiązkową flagą `--confirm` (oraz opcjonalnie `--with-config`).
- `backup.env.example` – szablon konfiguracji ścieżki NAS, retencji, szyfrowania i logów.
- `euprawnienia-backup.cron.example` – gotowy harmonogram `/etc/cron.d/euprawnienia`.

```bash
chmod +x scripts/backup.sh scripts/restore.sh scripts/verify_backup.sh

# 1. Utwórz lokalną konfigurację backupu
cp scripts/backup.env.example scripts/backup.env
chmod 600 scripts/backup.env
# Ustaw BACKUP_ROOT (np. /mnt/nas/euprawnienia-backups) oraz RETENTION_DAYS

# 2. (Zalecane) Klucz do szyfrowania archiwum konfiguracji (.env.prod + klucze prywatne)
openssl rand -base64 32 | sudo tee /root/.euprawnienia-backup.key > /dev/null
sudo chmod 600 /root/.euprawnienia-backup.key
# Następnie ustaw w scripts/backup.env:
# BACKUP_ENCRYPTION_PASSPHRASE_FILE="/root/.euprawnienia-backup.key"

# 3. Ręczne wykonanie i weryfikacja pierwszej kopii
sudo ./scripts/backup.sh
sudo ./scripts/verify_backup.sh /mnt/nas/euprawnienia-backups/euprawnienia_YYYYMMDD_HHMMSS

# 4. Instalacja harmonogramu cron (backup codziennie 02:30, weryfikacja w nd 03:30, maile 07:30)
sudo cp /opt/euprawnienia/scripts/euprawnienia-backup.cron.example /etc/cron.d/euprawnienia
sudo chmod 644 /etc/cron.d/euprawnienia

# 5. Odtwarzanie (wymaga jawnej flagi --confirm i weryfikuje SHA256SUMS):
sudo ./scripts/restore.sh /mnt/nas/euprawnienia-backups/euprawnienia_YYYYMMDD_HHMMSS --confirm
# Z jednoczesnym odtworzeniem konfiguracji i certyfikatów:
sudo ./scripts/restore.sh /mnt/nas/euprawnienia-backups/euprawnienia_YYYYMMDD_HHMMSS --confirm --with-config
```

> [!TIP]
> Klucz `/root/.euprawnienia-backup.key` przechowuj również w bezpiecznym miejscu poza serwerem `kp-oswiecim-docker` (np. menedżer haseł zespołu IT) – bez niego nie odszyfrujesz archiwum `config_*.tar.gz.gpg` na nowym hoście.

## 5. Procedura aktualizacji

1. Wykonaj kopię zapasową: `./scripts/backup.sh /mnt/nas/euprawnienia-backups`.
2. Zapisz aktualny commit jako punkt powrotu: `git rev-parse HEAD > .last_known_good_commit`.
3. Pobierz nową wersję: `git pull origin main`.
4. Przebuduj i uruchom: `docker compose -f docker-compose.prod.yml --env-file .env.prod up --build -d`.
5. Zweryfikuj:
   - `docker compose -f docker-compose.prod.yml ps` (wszystkie usługi `healthy`),
   - `curl -k https://localhost/api/v1/health/`,
   - logowanie i weryfikację integralności dziennika audytowego (`/api/v1/audit-events/verify/`).

## 6. Procedura wycofania (rollback)

```bash
PREV_COMMIT="$(cat .last_known_good_commit)"
git checkout "${PREV_COMMIT}"
docker compose -f docker-compose.prod.yml --env-file .env.prod up --build -d
# Jeśli aktualizacja wykonała niekompatybilną migrację bazy:
./scripts/restore.sh /mnt/nas/euprawnienia-backups/euprawnienia_<OST_KOPII> --confirm
```

## 7. Bezpieczeństwo sieciowe

- Usługa `db` (PostgreSQL 16) **nie publikuje żadnego portu** na interfejs hosta.
- Dostęp do podsieci można ograniczyć zmienną `DOCKER_SUBNET` (odkomentuj sekcję `ipam` w `docker-compose.prod.yml`).
- Interfejs HTTP (`80`) przekierowuje cały ruch na HTTPS (`443`) z nagłówkiem HSTS i restrykcyjnym CSP.
- Rotacja logów kontenerów jest włączona (`json-file`, `max-size: 10m`, `max-file: 5`).
- Opcjonalne przekazywanie logów do Wazuh / syslog można skonfigurować na poziomie Docker logging driver (`syslog`) lub poprzez agenta Wazuh monitorującego dziennik audytowy.
