# Model RBAC i maszyna stanów wniosków

## 1. Role i zakresy uprawnień (RBAC)

Jedna osoba może posiadać wiele ról jednocześnie. Dostęp do danych ograniczany jest przez przypisane zakresy (`org_unit` lub `system`).

| Funkcja / Moduł | Superadmin | Kierownik komórki | Właściciel systemu | Administrator systemu | Audytor | Użytkownik |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Dashboard (zakres roli) | Tak | Tak | Tak | Tak | Tak | Tak |
| Moje uprawnienia i wnioski | Tak | Tak | Tak | Tak | Tak | Tak |
| Składanie wniosków | Tak | Tak (tylko własna komórka) | Nie | Nie | Nie | Nie |
| Edycja/korekta zwróconego wniosku | Tak | Tak (własne wnioski) | Nie | Nie | Nie | Nie |
| Akceptacja / odrzucenie / zwrot pozycji | Tak* | Nie | Tak (przypisane systemy) | Nie | Nie | Nie |
| Przyjęcie i realizacja pozycji | Tak* | Nie | Nie | Tak (przypisane systemy) | Nie | Nie |
| Ewidencja uprawnień (odczyt) | Wszystkie | Własna komórka | Przypisane systemy | Przypisane systemy | Wszystkie | Tylko własne |
| Struktura organizacyjna (edycja) | Tak | Odczyt | Odczyt | Odczyt | Odczyt | Odczyt |
| Katalog systemów (edycja) | Tak | Odczyt | Odczyt | Odczyt | Odczyt | Odczyt |
| Katalog osób (odczyt) | Wszystkie | Własna komórka | Powiązane | Powiązane | Wszystkie | Tylko własny profil |
| Dokumenty PDF | Wszystkie | Własne/komórki | Powiązane systemy | Powiązane systemy | Wszystkie | Własne |
| Dziennik audytowy i integralność | Tak | Nie | Nie | Nie | Tak (odczyt) | Nie |
| Zarządzanie rolami i ustawieniami | Tak | Nie | Nie | Nie | Nie | Nie |

\* Nawet Superadministrator nie może zatwierdzić ani zrealizować własnego wniosku (chyba że w przyszłości zostanie włączona jawna procedura awaryjna; domyślnie blokada jest bezwzględna).

### Zasada rozdzielenia obowiązków (SoD)

- Wnioskodawca oraz osoba, której dotyczy wniosek, **nie mogą** zatwierdzać ani realizować własnego wniosku.
- Jeśli ustawienie `sod_block_same_approver_and_admin` jest włączone (domyślnie `true`), osoba, która zatwierdziła pozycję jako właściciel systemu, **nie może** samodzielnie potwierdzić jej realizacji jako administrator systemu (wyjątek możliwy wyłącznie dla innego administratora przypisanego do systemu lub po zmianie polityki przez Superadministratora).

## 2. Maszyna stanów pozycji wniosku (`RequestItem`)

```mermaid
stateDiagram-v2
    [*] --> DRAFT: utworzenie pozycji
    DRAFT --> PENDING_APPROVAL: złożenie wniosku
    DRAFT --> CANCELLED: anulowanie

    PENDING_APPROVAL --> APPROVED: zatwierdzenie (właściciel)
    PENDING_APPROVAL --> RETURNED: zwrot do poprawy (uzasadnienie wymagane)
    PENDING_APPROVAL --> REJECTED: odrzucenie (uzasadnienie wymagane)
    PENDING_APPROVAL --> CANCELLED: anulowanie (wnioskodawca / superadmin)

    RETURNED --> PENDING_APPROVAL: korekta i ponowne złożenie (nowa wersja)
    RETURNED --> CANCELLED: anulowanie

    APPROVED --> PENDING_FULFILLMENT: przekazanie do realizacji
    PENDING_FULFILLMENT --> IN_PROGRESS: przyjęcie do realizacji (admin)
    PENDING_FULFILLMENT --> FULFILLMENT_ISSUE: problem z realizacją (admin)
    PENDING_FULFILLMENT --> FULFILLED: bezpośrednie potwierdzenie realizacji (admin)

    IN_PROGRESS --> FULFILLED: potwierdzenie realizacji (admin)
    IN_PROGRESS --> FULFILLMENT_ISSUE: zgłoszenie problemu (admin)

    FULFILLMENT_ISSUE --> IN_PROGRESS: ponowne podjęcie realizacji (admin)
    FULFILLMENT_ISSUE --> FULFILLED: potwierdzenie realizacji po usunięciu problemu
    FULFILLMENT_ISSUE --> CANCELLED: anulowanie (superadmin)

    FULFILLED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

### Etykiety polskie statusów

| Kod | Etykieta PL |
| --- | --- |
| `DRAFT` | Robocza |
| `PENDING_APPROVAL` | Oczekuje na akceptację |
| `RETURNED` | Zwrócona do poprawy |
| `REJECTED` | Odrzucona |
| `APPROVED` | Zatwierdzona |
| `PENDING_FULFILLMENT` | Oczekuje na realizację |
| `IN_PROGRESS` | W realizacji |
| `FULFILLMENT_ISSUE` | Problem z realizacją |
| `FULFILLED` | Zrealizowana |
| `CANCELLED` | Anulowana |

## 3. Obliczanie statusu zbiorczego wniosku (`AccessRequest`)

Status zbiorczy obliczany jest deterministycznie na podstawie statusów wszystkich pozycji:

1. Wszystkie `DRAFT` → `DRAFT` (Roboczy).
2. Wszystkie `CANCELLED` → `CANCELLED` (Anulowany).
3. Wszystkie `REJECTED` → `REJECTED` (Odrzucony).
4. Wszystkie `FULFILLED` (lub `FULFILLED`/`CANCELLED` przy min. 1 `FULFILLED`) → `COMPLETED` (Zakończony) – uruchamia automatyczne generowanie PDF.
5. Wszystkie pozycje w stanach końcowych (`FULFILLED`, `REJECTED`, `CANCELLED`), przy czym występuje mieszanka `FULFILLED` i `REJECTED` → `PARTIALLY_COMPLETED` (Częściowo zrealizowany) – również uruchamia automatyczne generowanie PDF.
6. Występuje co najmniej jedna pozycja `RETURNED` → `RETURNED` (Zwrócony do poprawy).
7. Występuje co najmniej jedna pozycja `FULFILLMENT_ISSUE` → `FULFILLMENT_ISSUE` (Problem z realizacją).
8. Występuje co najmniej jedna pozycja `FULFILLED` obok nieukończonych → `PARTIALLY_FULFILLED` (Częściowo zrealizowany – w toku).
9. Występuje co najmniej jedna pozycja `IN_PROGRESS` lub `PENDING_FULFILLMENT` lub `APPROVED` obok `PENDING_APPROVAL`/`REJECTED` → `PARTIALLY_APPROVED` / `IN_FULFILLMENT` (W realizacji / Częściowo zatwierdzony).
10. Pozostałe (np. wszystkie `PENDING_APPROVAL`) → `PENDING_APPROVAL` (Oczekuje na akceptację).

## 4. Statusy ewidencji uprawnień (`Entitlement`)

- `ACTIVE` – Aktywne
- `EXPIRING` – Wygasające (data ważności ≤ 30 dni)
- `EXPIRED_NOT_REVOKED` – Wygasłe – nieodebrane (data ważności minęła, ale brak potwierdzonego odebrania przez administratora)
- `TO_VERIFY` – Do weryfikacji
- `PENDING_REVOCATION` – Oczekujące na odebranie
- `REVOKED` – Odebrane (rekord historyczny zachowany)

Upływ daty ważności **nigdy** nie zmienia statusu na `REVOKED`. Faktyczne odebranie wymaga potwierdzenia przez administratora systemu.
