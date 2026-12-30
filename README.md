# eUprawnienia – KP PSP Oświęcim

Elektroniczny system zarządzania uprawnieniami do systemów informatycznych w **Komendzie Powiatowej Państwowej Straży Pożarnej w Oświęcimiu**.

## Stan realizacji

Zrealizowano **Etap 1 – MVP**:
- Architektura modularna (Django 5 + DRF + PostgreSQL + React/TypeScript/Vite/Tailwind + Nginx + Docker Compose).
- Bezpieczne logowanie sesyjne (`HttpOnly`, CSRF, rate limiting, automatyczne wylogowanie po bezczynności).
- Tryb demonstracyjny (wyłącznie `ENVIRONMENT=development` i `DEMO_MODE=true` — twarda blokada w produkcji).
- Model RBAC z 6 rolami (`SUPERADMIN`, `ORG_MANAGER`, `SYSTEM_OWNER`, `SYSTEM_ADMIN`, `AUDITOR`, `USER`) oraz zakresami komórka/system.
- Zasada rozdzielenia obowiązków (SoD) i ochrona przed IDOR po stronie backendu.
- Hierarchiczna struktura organizacyjna z mapowaniem OU (pod integrację AD w Etapie 2).
- Katalog osób oraz edytowalny katalog systemów informatycznych i ról systemowych.
- Wielopozycyjny elektroniczny obieg wniosków z kontrolowaną maszyną stanów i wersjonowaniem (`WN/RRRR/NNNNNN`).
- Aktualizacja centralnej ewidencji uprawnień dopiero po potwierdzeniu realizacji przez administratora systemu.
- Automatyczne generowanie dokumentów PDF (**WeasyPrint** z pełną obsługą polskich znaków, kodem QR bez danych osobowych i sumą SHA-256).
- Niezmienny dziennik audytowy z łańcuchem skrótów SHA-256 i endpointem weryfikacji integralności.
- Dokumentacja OpenAPI/Swagger (`/api/docs/`).

## Dokumentacja projektowa

- [01 – Architektura](docs/01-architektura.md)
- [02 – Diagram ERD i integralność danych](docs/02-erd.md)
- [03 – Model RBAC i maszyna stanów](docs/03-rbac-i-maszyna-stanow.md)
- [04 – Plan implementacji (Etapy 1–4)](docs/04-plan-implementacji.md)

## Szybkie uruchomienie lokalne (Docker Compose)

```bash
cp .env.example .env
docker compose up --build -d
```

Po uruchomieniu aplikacja jest dostępna pod adresem:
- **Frontend**: http://localhost:8080
- **API OpenAPI / Swagger**: http://localhost:8080/api/docs/
- **Healthcheck**: http://localhost:8080/api/v1/health/

### Konta demonstracyjne (tylko środowisko `development`)

Hasło dla wszystkich kont demo: `DemoPass!2026`

- `superadmin.demo` – Superadministrator
- `kierownik.jrg` – Kierownik JRG Oświęcim
- `kierownik.op` – Kierownik Wydziału Operacyjnego
- `wlasciciel.it` – Właściciel systemów IT
- `admin.it` – Administrator systemów IT
- `audytor.szbi` – Audytor SZBI
- `jan.nowak` – Użytkownik (JRG Oświęcim)

## Uruchomienie testów backendu

```bash
docker compose exec backend python manage.py test apps.requests_workflow
```

> **Uwaga bezpieczeństwa:** Dane demonstracyjne zawierają wyłącznie fikcyjne osoby i przykładowe systemy. Nie używaj ich w środowisku produkcyjnym. Nie wdrażano żadnych zmian na serwerze docelowym `kp-oswiecim-docker`.