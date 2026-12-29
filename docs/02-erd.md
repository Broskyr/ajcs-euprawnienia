# Model danych – diagram ERD (eUprawnienia)

Poniższy diagram przedstawia docelowy model relacyjny aplikacji **eUprawnienia**, uwzględniający wszystkie encje wymagane dla pełnego cyklu życia dostępu. Encje oznaczone w Etapie 1 MVP są wdrożone w pierwszych migracjach bazy danych; pozostałe stanowią przygotowaną architekturę pod Etapy 2–3.

```mermaid
erDiagram
    ORGANIZATIONAL_UNIT {
        uuid id PK
        string name
        string short_name
        uuid parent_id FK
        uuid manager_id FK
        string ad_ou_dn
        boolean is_active
    }

    USER {
        uuid id PK
        string username
        string email
        string first_name
        string last_name
        string display_name
        string position
        uuid org_unit_id FK
        boolean is_active
        boolean is_emergency_admin
        boolean is_ad_user
        datetime last_login
    }

    AD_IDENTITY {
        uuid id PK
        uuid user_id FK
        string source_domain
        string object_guid
        string sam_account_name
        string user_principal_name
        string distinguished_name
        string department
        string manager_dn
        boolean ad_enabled
        datetime last_synced_at
    }

    ROLE {
        uuid id PK
        string code
        string name
        string description
    }

    ROLE_ASSIGNMENT {
        uuid id PK
        uuid user_id FK
        uuid role_id FK
        uuid org_unit_id FK
        uuid system_id FK
        boolean is_active
        datetime assigned_at
    }

    SYSTEM_CATALOG {
        uuid id PK
        string code
        string name
        text description
        string category
        uuid owner_id FK
        string criticality
        boolean requires_justification
        int review_frequency_days
        boolean allows_temporary_access
        int max_temporary_days
        text security_requirements
        boolean is_active
    }

    SYSTEM_ADMIN {
        uuid id PK
        uuid system_id FK
        uuid user_id FK
    }

    SYSTEM_ROLE {
        uuid id PK
        uuid system_id FK
        string code
        string name
        text description
        boolean is_privileged
        boolean is_active
    }

    JOB_PROFILE {
        uuid id PK
        string name
        text description
        boolean is_active
    }

    ACCESS_REQUEST {
        uuid id PK
        string request_number
        string request_type
        string aggregate_status
        int current_version
        uuid requester_id FK
        uuid subject_user_id FK
        uuid org_unit_id FK
        string subject_position
        text justification
        text notes
        datetime created_at
        datetime submitted_at
        datetime completed_at
    }

    REQUEST_VERSION {
        uuid id PK
        uuid request_id FK
        int version_number
        jsonb snapshot
        uuid created_by_id FK
        string change_reason
        datetime created_at
    }

    REQUEST_ITEM {
        uuid id PK
        uuid request_id FK
        int version_number
        uuid system_id FK
        uuid system_role_id FK
        string operation_type
        string status
        date valid_from
        date valid_until
        uuid approver_id FK
        uuid assigned_admin_id FK
        text item_notes
        text technical_notes
        datetime approved_at
        datetime fulfilled_at
        int row_version
    }

    DECISION {
        uuid id PK
        uuid request_item_id FK
        int version_number
        uuid actor_id FK
        string actor_name
        string actor_role
        uuid acting_for_id FK
        string decision
        text justification
        string status_before
        string status_after
        datetime created_at
    }

    FULFILLMENT {
        uuid id PK
        uuid request_item_id FK
        uuid admin_id FK
        string action
        string account_identifier
        text technical_notes
        string status_before
        string status_after
        datetime created_at
    }

    ENTITLEMENT {
        uuid id PK
        uuid user_id FK
        uuid system_id FK
        uuid system_role_id FK
        string account_identifier
        string status
        date granted_at
        date valid_until
        text grant_basis
        uuid source_request_item_id FK
        uuid approved_by_id FK
        uuid fulfilled_by_id FK
        date last_reviewed_at
        date next_review_at
        date revoked_at
        text revoke_basis
        boolean needs_verification
    }

    ENTITLEMENT_HISTORY {
        uuid id PK
        uuid entitlement_id FK
        uuid actor_id FK
        string event_type
        jsonb previous_state
        jsonb new_state
        text reason
        uuid request_item_id FK
        datetime created_at
    }

    DOCUMENT {
        uuid id PK
        uuid request_id FK
        int version_number
        string document_number
        string file_path
        string sha256_hash
        uuid verification_token
        uuid generated_by_id FK
        datetime generated_at
    }

    ACCESS_REVIEW {
        uuid id PK
        uuid system_id FK
        uuid owner_id FK
        date due_date
        string status
        datetime completed_at
    }

    REVIEW_DECISION {
        uuid id PK
        uuid review_id FK
        uuid entitlement_id FK
        uuid actor_id FK
        string decision
        text comment
        datetime created_at
    }

    SUBSTITUTION {
        uuid id PK
        uuid principal_id FK
        uuid deputy_id FK
        string scope_type
        uuid org_unit_id FK
        uuid system_id FK
        date start_date
        date end_date
        boolean is_active
    }

    NOTIFICATION {
        uuid id PK
        uuid recipient_id FK
        string event_type
        string title
        text message
        string target_url
        boolean is_read
        datetime created_at
    }

    AUDIT_EVENT {
        uuid id PK
        uuid actor_id FK
        string actor_username
        string action
        string object_type
        string object_id
        string result
        string correlation_id
        string ip_address
        jsonb metadata
        string prev_hash
        string entry_hash
        datetime created_at
    }

    SYNC_HISTORY {
        uuid id PK
        string source
        string status
        int created_count
        int updated_count
        int disabled_count
        text error_message
        datetime started_at
        datetime finished_at
    }

    APP_SETTING {
        string key PK
        jsonb value
        text description
        datetime updated_at
    }

    ORGANIZATIONAL_UNIT ||--o{ ORGANIZATIONAL_UNIT : "parent"
    ORGANIZATIONAL_UNIT ||--o{ USER : "contains"
    USER ||--o{ AD_IDENTITY : "links"
    USER ||--o{ ROLE_ASSIGNMENT : "has"
    ROLE ||--o{ ROLE_ASSIGNMENT : "assigned"
    ORGANIZATIONAL_UNIT ||--o{ ROLE_ASSIGNMENT : "scopes"
    SYSTEM_CATALOG ||--o{ ROLE_ASSIGNMENT : "scopes"
    USER ||--o{ SYSTEM_CATALOG : "owns"
    SYSTEM_CATALOG ||--o{ SYSTEM_ADMIN : "administered_by"
    USER ||--o{ SYSTEM_ADMIN : "administers"
    SYSTEM_CATALOG ||--o{ SYSTEM_ROLE : "defines"
    USER ||--o{ ACCESS_REQUEST : "requests"
    USER ||--o{ ACCESS_REQUEST : "subject_of"
    ACCESS_REQUEST ||--o{ REQUEST_VERSION : "versions"
    ACCESS_REQUEST ||--o{ REQUEST_ITEM : "contains"
    SYSTEM_CATALOG ||--o{ REQUEST_ITEM : "targets"
    SYSTEM_ROLE ||--o{ REQUEST_ITEM : "targets"
    REQUEST_ITEM ||--o{ DECISION : "records"
    REQUEST_ITEM ||--o{ FULFILLMENT : "tracks"
    USER ||--o{ ENTITLEMENT : "holds"
    SYSTEM_CATALOG ||--o{ ENTITLEMENT : "grants"
    SYSTEM_ROLE ||--o{ ENTITLEMENT : "grants"
    ENTITLEMENT ||--o{ ENTITLEMENT_HISTORY : "logs"
    ACCESS_REQUEST ||--o{ DOCUMENT : "generates"
    SYSTEM_CATALOG ||--o{ ACCESS_REVIEW : "undergoes"
    ACCESS_REVIEW ||--o{ REVIEW_DECISION : "contains"
    USER ||--o{ SUBSTITUTION : "replaces"
    USER ||--o{ NOTIFICATION : "receives"
    USER ||--o{ AUDIT_EVENT : "acts"
```

## Kluczowe ograniczenia integralności

1. **Unikalność tożsamości AD**: `(source_domain, object_guid)` jest kluczem unikalnym.
2. **Unikalność numeru wniosku**: `request_number` w formacie `WN/RRRR/NNNNNN` generowany sekwencyjnie w transakcji.
3. **Brak usuwania historii**: rekordy `DECISION`, `FULFILLMENT`, `ENTITLEMENT_HISTORY`, `DOCUMENT`, `AUDIT_EVENT` są chronione przed usuwaniem (`on_delete=PROTECT` lub `SET_NULL`).
4. **Spójność statusu**: `REQUEST_ITEM.row_version` oraz `select_for_update()` zabezpieczają przed wyścigami przy równoczesnej realizacji.
5. **Integralność dokumentów PDF**: każda wersja dokumentu zapisywana jest jako osobny rekord z `sha256_hash` i unikalnym `verification_token`.
