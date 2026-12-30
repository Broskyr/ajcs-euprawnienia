# Architektura systemu eUprawnienia – KP PSP Oświęcim

## 1. Cel i zakres

**eUprawnienia** to wewnętrzna aplikacja webowa dla Komendy Powiatowej Państwowej Straży Pożarnej w Oświęcimiu, zastępująca papierowy obieg wniosków o nadanie, modyfikację i odebranie uprawnień do systemów informatycznych oraz ręczną ewidencję dostępów.

System obejmuje pełny cykl życia dostępu:
1. Złożenie wniosku (wielopozycyjnego, z wersjonowaniem).
2. Niezależną akceptację każdej pozycji przez właściciela systemu (lub zastępcę).
3. Realizację i potwierdzenie wykonania przez administratora systemu.
4. Automatyczną aktualizację centralnej ewidencji uprawnień dopiero po potwierdzeniu realizacji.
5. Automatyczne generowanie dokumentu PDF (z kodem QR i sumą kontrolną SHA-256) po zakończeniu obiegu.
6. Okresowe przeglądy uprawnień (recertyfikację), offboarding, raportowanie i audytowalność (niezmienny dziennik zdarzeń z łańcuchem skrótów SHA-256).

## 2. Stos technologiczny

Zastosowano dokładnie proponowany stos technologiczny bez zmian:

| Warstwa | Technologia | Uzasadnienie |
| --- | --- | --- |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS | Nowoczesny, typowany SPA o wysokiej responsywności i czytelnym systemie stylów |
| Wykresy i ikony | Recharts, Lucide React | Lekkie biblioteki dla wskaźników KPI, wykresów statusów i spójnej ikonografii |
| Backend | Python 3.12, Django 5, Django REST Framework | Dojrzały framework z transakcyjnością ORM, ochroną CSRF/XSS/SQLi i bogatym ekosystemem bezpieczeństwa |
| Dokumentacja API | `drf-spectacular` (OpenAPI 3 / Swagger UI) | Automatycznie generowany kontrakt API dostępny pod `/api/schema/` oraz `/api/docs/` |
| Baza danych | PostgreSQL 16 | Integralność referencyjna, blokady wierszowe `SELECT FOR UPDATE`, JSONB dla audytu |
| Generowanie PDF | WeasyPrint + fonty DejaVu/Liberation | Pełna obsługa polskich znaków diakrytycznych, CSS Paged Media, kody QR (`qrcode`) |
| Reverse Proxy | Nginx | Terminacja ruchu, nagłówki bezpieczeństwa, CSP, serwowanie SPA i proxy do API |
| Konteneryzacja | Docker, Docker Compose | Spójne środowisko deweloperskie i produkcyjne (`kp-oswiecim-docker`) |
| Uwierzytelnianie domenowe | Active Directory (LDAPS) + tryb dev demo | Bezpieczne uwierzytelnianie produkcyjne z wyłącznym trybem demo w środowisku deweloperskim |

## 3. Architektura modularna (Django Apps)

Backend zorganizowano w spójne moduły domenowe pod katalogiem `backend/apps/`:

- `accounts` – użytkownicy, tożsamości AD (`objectGUID` + domena źródłowa), role RBAC, przypisania ról z zakresem (`org_unit` / `system`), zastępstwa, sesje, logowanie lokalne/demo i awaryjne konto administratora.
- `organization` – hierarchiczna struktura komórek organizacyjnych (nazwa, skrót, komórka nadrzędna, kierownik, zastępcy, mapowanie OU/atrybutów AD, status aktywności).
- `systems` – katalog systemów informatycznych (krytyczność, właściciele, administratorzy, role systemowe, zasady akceptacji, częstotliwość przeglądów, ustawienia dostępu czasowego).
- `requests_workflow` – wnioski, wersje wniosków, pozycje wniosków, kontrolowana maszyna stanów, decyzje właścicieli, realizacje administratorów, zadania i profilowanie stanowiskowe.
- `entitlements` – centralna ewidencja uprawnień, historia zmian, statusy cyklu życia (`Aktywne`, `Wygasające`, `Wygasłe – nieodebrane`, `Do weryfikacji`, `Oczekujące na odebranie`, `Odebrane`), macierz uprawnień.
- `documents` – generowanie i trwałe składowanie PDF z kodem QR i sumą SHA-256, niezmienne wersje dokumentów, bezpieczne pobieranie z kontrolą dostępu i weryfikacja dokumentu.
- `audit` – dziennik audytowy odporny na modyfikacje (append-only w API), łańcuch skrótów SHA-256 (`prev_hash`, `entry_hash`) do wykrywania manipulacji, identyfikator korelacyjny, brak sekretów w logach.
- `core` – wspólne ustawienia, dashboard, powiadomienia wewnętrzne, bezpieczna obsługa błędów, nagłówki bezpieczeństwa i konfiguracja OpenAPI.

## 4. Architektura bezpieczeństwa

1. **Autoryzacja po stronie backendu**: każda operacja sprawdza rolę użytkownika, przypisanie do komórki organizacyjnej lub systemu oraz uprawnienia na poziomie obiektu (ochrona przed IDOR).
2. **Sesje HttpOnly + CSRF**: uwierzytelnianie oparte na bezpiecznych ciasteczkach sesyjnych (`HttpOnly`, `SameSite=Lax`, `Secure` w produkcji), z ochroną CSRF oraz automatycznym wygaszaniem po bezczynności (`SESSION_INACTIVITY_TIMEOUT_SECONDS`).
3. **Ograniczenie prób logowania**: mechanizm rate limiting na endpointzie `/api/v1/auth/login/` oraz rejestrowanie nieudanych prób w dzienniku audytowym.
4. **Rozdzielenie obowiązków (SoD)**: użytkownik nie może samodzielnie zatwierdzić ani zrealizować własnego wniosku; konfigurowalna blokada sytuacji, w której ta sama osoba jednocześnie zatwierdza i realizuje tę samą pozycję.
5. **Transakcyjność i blokady optymistyczne/pesymistyczne**: wszystkie zmiany statusów pozycji i aktualizacje ewidencji wykonywane są w blokach `transaction.atomic()` z użyciem `select_for_update()`, co eliminuje równoczesną i powtórną realizację.
6. **Bezpieczny tryb demo**: aktywny wyłącznie gdy `DEMO_MODE=true` oraz `ENVIRONMENT=development`. W produkcji (`ENVIRONMENT=production`) próba uruchomienia z `DEMO_MODE=true` kończy się błędem startu aplikacji.
7. **Kody QR i PDF**: kod QR zawiera wyłącznie niejawny identyfikator weryfikacyjny dokumentu (np. URL `/documents/verify/<uuid>`) bez danych osobowych. Dostęp do pliku PDF oraz szczegółów weryfikacji wymaga uwierzytelnienia i odpowiednich uprawnień.
8. **Dziennik audytowy**: brak endpointów `PUT`/`PATCH`/`DELETE`; każdy wpis posiada `prev_hash` i `entry_hash` (SHA-256) oraz udostępnia endpoint weryfikacji integralności łańcucha.

## 5. Architektura uruchomienia lokalnego i produkcyjnego

```mermaid
flowchart LR
    U["Przeglądarka (sieć służbowa)"] --> N["Nginx Reverse Proxy (:8080 dev / :443 prod)"]
    N --> F["Frontend SPA (React/Vite)"]
    N --> B["Backend API (Django/DRF + Gunicorn)"]
    B --> DB["PostgreSQL 16 (sieć wewnętrzna, brak portu na hoście)"]
    B --> V["Wolumen dokumentów PDF (trwały)"]
    B -.-> AD["Active Directory (LDAPS :636, etap 2)"]
    B -.-> SMTP["Serwer SMTP (etap 2)"]
    B -.-> WAZUH["Wazuh / Syslog (opcjonalnie)"]
```

## 6. Środowiska i ograniczenia Etapu 1

- **Etap 1 (MVP)** dostarcza kompletną, działającą lokalnie aplikację z logowaniem lokalnym (tryb demo z fikcyjnymi użytkownikami), pełnym RBAC, strukturą organizacyjną, katalogiem osób i systemów, wielopozycyjnym obiegiem wniosków z wersjonowaniem, akceptacją, realizacją, aktualizacją ewidencji, generowaniem PDF (WeasyPrint + QR + SHA-256), dashboardem i dziennikiem audytowym.
- **Integracja z produkcyjnym AD (LDAPS), SMTP, importer XLSX/CSV, macierz eksportów, okresowe przeglądy, offboarding, profile stanowiskowe i zastępstwa** są zaplanowane jako kolejne etapy (2–4), przy czym model danych Etapu 1 uwzględnia już kluczowe struktury (m.in. `ADIdentity`, `OrganizationalUnit.ad_ou_dn`, `System.review_frequency_days`, `AuditEvent.hash`).
- Nie wdrożono żadnych zmian na docelowym serwerze produkcyjnym `kp-oswiecim-docker`.
