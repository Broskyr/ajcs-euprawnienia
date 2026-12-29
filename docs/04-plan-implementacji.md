# Plan implementacji – eUprawnienia

## Etap 1 – MVP (realizowany teraz)

- [x] Analiza wymagań, architektura, ERD, model RBAC i maszyna stanów.
- [ ] Struktura repozytorium, Dockerfile, `docker-compose.yml`, Nginx, `.env.example`.
- [ ] Backend Django + DRF + PostgreSQL:
  - [ ] Modele i migracje (`accounts`, `organization`, `systems`, `requests_workflow`, `entitlements`, `documents`, `audit`, `core`).
  - [ ] Bezpieczeństwo: sesje HttpOnly, CSRF, rate limiting logowania, blokada SoD, `select_for_update()`, niezmienny dziennik audytowy SHA-256.
  - [ ] Elektroniczny obieg wielopozycyjnych wniosków z wersjonowaniem.
  - [ ] Automatyczna aktualizacja ewidencji po potwierdzeniu realizacji (nigdy po samej akceptacji).
  - [ ] Automatyczne generowanie dokumentów PDF (WeasyPrint + QR + SHA-256 + obsługa polskich znaków).
  - [ ] OpenAPI/Swagger (`/api/docs/`).
  - [ ] Komenda inicjująca dane demonstracyjne i bezpieczne konto awaryjnego administratora.
- [ ] Frontend React + TypeScript + Vite + Tailwind CSS:
  - [ ] Motyw KP PSP Oświęcim (ciemnogranatowy sidebar, jasny obszar roboczy, czerwone akcenty PSP, tryb ciemny).
  - [ ] Ekran logowania z obsługą sesji i czytelnym wskazaniem trybu demonstracyjnego.
  - [ ] Dashboard dopasowany do roli (KPI, wykres statusów wniosków, zadania, alerty, ostatnie zdarzenia).
  - [ ] Moduły: Moje uprawnienia, Wnioski (lista, kreator wielopozycyjny, szczegóły, wersjonowanie, korekta), Moje akceptacje, Zadania do realizacji, Ewidencja uprawnień, Osoby, Struktura organizacyjna, Systemy, Dokumenty (podgląd, pobieranie, weryfikacja QR), Dziennik audytowy (z weryfikacją integralności), Ustawienia (podstawowe).
- [ ] Testy automatyczne backendu (RBAC, maszyna stanów, IDOR, SoD, wersjonowanie, ewidencja, PDF, audyt) oraz build produkcyjny frontendu.
- [ ] Uruchomienie pełnego stosu w Docker Compose i weryfikacja end-to-end.

## Etap 2 – Integracje (kolejny etap)

- Active Directory / LDAPS z weryfikacją certyfikatu serwera.
- Harmonogram synchronizacji użytkowników (ręczna + automatyczna + historia/błędy).
- Alerty o wyłączonych/usuniętych kontach AD bez automatycznego usuwania historii.
- Powiadomienia e-mail (SMTP).
- Importer XLSX/CSV (podgląd, mapowanie kolumn, tryb próbny, walidacja, dedykowany importer `Ewidencja_uprawnien_KP_PSP.xlsx`).

## Etap 3 – Zarządzanie cyklem życia dostępów

- Interaktywna macierz uprawnień z eksportem XLSX/PDF.
- Okresowe przeglądy uprawnień (recertyfikacja).
- Profile stanowiskowe.
- Zastępstwa kierowników i właścicieli systemów.
- Moduł offboardingu.
- Zaawansowane raporty (12 zestawień z filtrowaniem i eksportem).

## Etap 4 – Przygotowanie produkcyjne (`kp-oswiecim-docker`)

- `docker-compose.prod.yml` (brak wystawionego portu PostgreSQL, dedykowana sieć, limity zasobów, rotacja logów, HTTPS/wewnętrzne certyfikaty).
- Skrypty kopii zapasowych i odtwarzania bazy + wolumenu dokumentów PDF (integracja z backupem na NAS).
- Audyt bezpieczeństwa, testy wydajnościowe i pełny raport 26 scenariuszy akceptacyjnych.
- Procedura aktualizacji i rollbacku.
