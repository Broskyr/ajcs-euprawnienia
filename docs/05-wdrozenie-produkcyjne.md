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

```bash
chmod +x scripts/backup.sh scripts/restore.sh

# Ręczna kopia zapasowa (np. bezpośrednio na zamontowany udział NAS):
./scripts/backup.sh /mnt/nas/euprawnienia-backups

# Przykład harmonogramu cron (codziennie o 02:30):
# 30 2 * * * cd /opt/euprawnienia && ./scripts/backup.sh /mnt/nas/euprawnienia-backups >> /var/log/euprawnienia-backup.log 2>&1

# Odtwarzanie (wymaga jawnej flagi --confirm i weryfikuje SHA256SUMS):
./scripts/restore.sh /mnt/nas/euprawnienia-backups/euprawnienia_YYYYMMDD_HHMMSS --confirm
```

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
