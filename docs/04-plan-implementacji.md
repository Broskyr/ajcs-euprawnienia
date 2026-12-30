# Plan implementacji – eUprawnienia

## Etap 1 – MVP (zrealizowany)

- [x] Analiza wymagań, architektura, ERD, model RBAC i maszyna stanów.
- [x] Struktura repozytorium, Dockerfile, `docker-compose.yml`, Nginx, `.env.example`.
- [x] Backend Django + DRF + PostgreSQL (`accounts`, `organization`, `systems`, `requests_workflow`, `entitlements`, `documents`, `audit`, `core`).
- [x] Bezpieczeństwo: sesje HttpOnly, CSRF, rate limiting logowania, blokada SoD, `select_for_update(of=('self',))`, niezmienny dziennik audytowy SHA-256.
- [x] Elektroniczny obieg wielopozycyjnych wniosków z wersjonowaniem.
- [x] Automatyczna aktualizacja ewidencji po potwierdzeniu realizacji (nigdy po samej akceptacji).
- [x] Automatyczne generowanie dokumentów PDF (WeasyPrint + QR + SHA-256 + obsługa polskich znaków).
- [x] OpenAPI/Swagger (`/api/docs/`).
- [x] Dane demonstracyjne i bezpieczne konto awaryjnego administratora.
- [x] Frontend React + TypeScript + Vite + Tailwind CSS (motyw KP PSP Oświęcim, tryb ciemny).
- [x] Testy automatyczne backendu (`apps.requests_workflow`) i weryfikacja działania lokalnie w Docker Compose.

## Etap 2 – Integracje (zrealizowany)

- [x] Active Directory / LDAPS (`ldap3`) z weryfikacją certyfikatu TLS i kontem technicznym ze zmiennych środowiskowych.
- [x] Synchronizacja pełna i przyrostowa (`objectGUID` + domena źródłowa) + bezpieczna symulacja w trybie deweloperskim.
- [x] Alerty o wyłączonych kontach AD bez automatycznego usuwania historii ani ewidencji.
- [x] Historia synchronizacji (`SyncHistory`) oraz mapowanie grup AD na role (`ADGroupMapping`).
- [x] Powiadomienia e-mail (SMTP) z testem wysyłki z panelu administratora.
- [x] Importer XLSX/CSV (`users`, `systems`, `system_roles`, `entitlements`) z podglądem, walidacją, wykrywaniem duplikatów, trybem próbnym i oznaczaniem brakujących podstaw jako `TO_VERIFY` (obsługa nagłówków `Ewidencja_uprawnien_KP_PSP.xlsx`).
- [x] Panel frontendowy **Integracje i import** (`/integrations`).
- [x] Testy automatyczne backendu (`apps.integrations`).

## Etap 3 – Zarządzanie cyklem życia dostępów (zrealizowany)

- [x] Interaktywna macierz uprawnień (`/matrix`) z filtrowaniem, podglądem szczegółów komórki i eksportem XLSX/CSV.
- [x] Okresowe przeglądy uprawnień / recertyfikacja (`/reviews`) z decyzjami właściciela i automatycznym tworzeniem wniosku o odebranie.
- [x] Profile stanowiskowe (`/profiles`) z 6 przykładowymi profilami demo.
- [x] Zastępstwa kierowników i właścicieli systemów (`/substitutions`).
- [x] Moduł offboardingu (`/offboarding`) z inicjowaniem zbiorczego odebrania (`BULK_REVOKE`).
- [x] Zaawansowane raporty (`/reports`) z podglądem i eksportem CSV/XLSX.
- [x] Testy automatyczne backendu (`apps.lifecycle`).

## Etap 4 – Przygotowanie produkcyjne (`kp-oswiecim-docker`)

- `docker-compose.prod.yml` (brak wystawionego portu PostgreSQL, dedykowana sieć, limity zasobów, rotacja logów, HTTPS/wewnętrzne certyfikaty).
- Skrypty kopii zapasowych i odtwarzania bazy + wolumenu dokumentów PDF (integracja z backupem na NAS).
- Audyt bezpieczeństwa, testy wydajnościowe i pełny raport 26 scenariuszy akceptacyjnych.
- Procedura aktualizacji i rollbacku.
