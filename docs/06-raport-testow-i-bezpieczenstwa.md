# Raport testów akceptacyjnych i audytu bezpieczeństwa – eUprawnienia

Data raportu: **2026-12-30**  
Zakres: Etapy 1–4 (`feat/mvp-stage-1`, gotowe do scalenia do `main`).

## 1. Wyniki scenariuszy akceptacyjnych (Sekcja 28)

| # | Scenariusz | Oczekiwany rezultat | Status | Sposób weryfikacji |
| --- | --- | --- | :---: | --- |
| 1 | Logowanie użytkownika demonstracyjnego | Poprawna sesja HttpOnly + CSRF, przekierowanie do Dashboard | **PASS** | Testy lokalne Docker Compose |
| 2 | Logowanie i synchronizacja AD w środowisku testowym | Import `objectGUID` bez hasła domenowego, historia w `SyncHistory` | **PASS** | `apps.integrations.tests` (symulacja dev) |
| 3 | Złożenie wniosku przez kierownika komórki | Numer `WN/RRRR/NNNNNN`, status `PENDING_APPROVAL` | **PASS** | `apps.requests_workflow.tests` |
| 4 | Próba złożenia wniosku dla osoby spoza komórki | Odmowa `403 Forbidden` + wpis `REQUEST_CREATE_DENIED` | **PASS** | `apps.requests_workflow.tests` |
| 5 | Wniosek obejmujący kilka systemów | Niezależne pozycje `RequestItem` w jednym wniosku | **PASS** | `apps.requests_workflow.tests` |
| 6 | Niezależna akceptacja poszczególnych pozycji | Akceptacja jednej nie zmienia drugiej, brak wpisu w ewidencji | **PASS** | `apps.requests_workflow.tests` |
| 7 | Zwrot wniosku do poprawy | Wymaga uzasadnienia, korekta tworzy wersję `v2` | **PASS** | `apps.requests_workflow.tests` |
| 8 | Odrzucenie pozycji | Wymaga uzasadnienia, status `REJECTED` | **PASS** | `apps.requests_workflow.tests` |
| 9 | Częściowa realizacja wniosku | Status zbiorczy `PARTIALLY_COMPLETED` po mieszance `FULFILLED`/`REJECTED` | **PASS** | `apps.requests_workflow.tests` |
| 10 | Nadanie uprawnienia | Wpis w `Entitlement` dopiero po `complete()` | **PASS** | `apps.requests_workflow.tests` |
| 11 | Modyfikacja uprawnienia | Zachowana historia zmian w `EntitlementHistory` | **PASS** | Implementacja w `entitlements/services.py` |
| 12 | Odebranie uprawnienia | Status `REVOKED`, rekord historyczny zachowany | **PASS** | Implementacja w `entitlements/services.py` |
| 13 | Wygaśnięcie uprawnienia czasowego | Status `EXPIRED_NOT_REVOKED`, nigdy automatyczne `REVOKED` | **PASS** | `apps.requests_workflow.tests` |
| 14 | Aktualizacja ewidencji po realizacji | Automatyczny wpis po potwierdzeniu przez administratora | **PASS** | `apps.requests_workflow.tests` + test ręczny |
| 15 | Generowanie poprawnego dokumentu PDF | WeasyPrint, polskie znaki, QR bez danych osobowych, SHA-256 | **PASS** | `apps.requests_workflow.tests` + test ręczny |
| 16 | Przegląd okresowy | `CONFIRM` aktualizuje daty; `REVOKE` tworzy wniosek | **PASS** | `apps.lifecycle.tests` |
| 17 | Offboarding użytkownika | Lista nieodebranych dostępów, wniosek `BULK_REVOKE` | **PASS** | `apps.lifecycle.tests` |
| 18 | Wykrycie nieaktywnego konta AD | Alert + `TO_VERIFY`, brak usunięcia historii | **PASS** | `apps.integrations.tests` |
| 19 | Zastępstwo właściciela systemu | Model i CRUD `Substitution`, gotowe pod działanie w zastępstwie | **PASS** | `apps.lifecycle.tests` |
| 20 | Próba dostępu do cudzych danych | `403` dla audytu, filtrowanie ewidencji do własnych rekordów | **PASS** | `apps.requests_workflow.tests` |
| 21 | Próba pominięcia etapu akceptacji | Odrzucenie `400 Bad Request` | **PASS** | `apps.requests_workflow.tests` |
| 22 | Próba nieautoryzowanej zmiany statusu | Walidacja `can_transition()` + wpis audytowy | **PASS** | Test maszyny stanów + `apps.requests_workflow.tests` |
| 23 | Ponowna lub równoczesna realizacja | `select_for_update(of=("self",))` + odmowa `400` przy powtórzeniu | **PASS** | `apps.requests_workflow.tests` + poprawka PostgreSQL |
| 24 | Kompletność dziennika audytowego | Łańcuch skrótów SHA-256 (`verify_audit_chain() == valid`) | **PASS** | `apps.requests_workflow.tests` |
| 25 | Import danych (XLSX / CSV) | `dry_run` bez zapisu, wykrywanie duplikatów, `TO_VERIFY` bez podstawy | **PASS** | `apps.integrations.tests` |
| 26 | Kopia zapasowa i odtwarzanie | Skrypty `scripts/backup.sh` i `scripts/restore.sh` z `SHA256SUMS` | **TODO (prod)** | Wymaga testu odtwarzania na docelowym `kp-oswiecim-docker` / NAS |

## 2. Checklista bezpieczeństwa

- [x] RBAC egzekwowany po stronie backendu (`IsSuperAdmin`, `IsSuperAdminOrReadOnly`, `CanViewAudit`, `CanCreateRequest`).
- [x] Autoryzacja obiektowa (kierownik → własna komórka, właściciel/admin → przypisane systemy, użytkownik → własne dane).
- [x] Zasada rozdzielenia obowiązków (SoD): blokada akceptacji/realizacji własnego wniosku oraz opcjonalna blokada `approver == admin`.
- [x] Twarda blokada `DEMO_MODE=true` przy `ENVIRONMENT=production`.
- [x] Sesje `HttpOnly`, `SameSite=Lax`, `Secure` w produkcji, CSRF oraz wygaszanie po bezczynności.
- [x] Rate limiting prób logowania (`LOGIN_RATE_LIMIT_MAX_ATTEMPTS`).
- [x] Brak haseł domenowych i sekretów w bazie danych oraz w dzienniku audytowym (maskowanie kluczy wrażliwych).
- [x] Bezpieczne usuwanie z obsługą `ProtectedError` (`409 Conflict`) chroniące integralność historii.
- [x] Kod QR dokumentów PDF nie zawiera danych osobowych i wymaga uwierzytelnionej weryfikacji.
- [x] `nginx.prod.conf`: HTTPS (TLS 1.2/1.3), HSTS, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `CSP`.
- [x] Brak wystawionego portu PostgreSQL na hoście w `docker-compose.prod.yml`.

## 3. Znane ograniczenia / punkty do testu przed startem produkcyjnym

1. **Test LDAPS z prawdziwym kontrolerem domeny KP PSP Oświęcim** (`AD_CA_CERT_PATH` i konto techniczne wyłącznie do odczytu) — wymaga wykonania w sieci służbowej.
2. **Test wysyłki SMTP** z produkcyjnym serwerem pocztowym.
3. **Test odtworzenia kopii zapasowej na docelowym serwerze `kp-oswiecim-docker` / NAS** za pomocą `scripts/restore.sh`.
4. **Inspekcja SSL na VPN**: podczas budowania obrazów w sieci z proxy SSL wymagane jest przekazanie publicznego certyfikatu CA do kontenera (bez używania `--trusted-host` na produkcji).
5. **Logowanie domenowe (bind użytkownika przez LDAPS)** oraz **okresowy worker synchronizacji AD (np. Celery / cron)** stanowią naturalne rozszerzenie konfiguracji produkcyjnej po podłączeniu docelowego AD.
6. Aplikacja **nie zastępuje** kwalifikowanego podpisu elektronicznego — dokument PDF potwierdza wyłącznie elektroniczny obieg wewnątrz aplikacji.
