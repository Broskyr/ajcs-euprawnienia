export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface UserSummary {
  id: string;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  display_name: string;
  full_display_name: string;
  position: string;
  org_unit: string | null;
  org_unit_name: string | null;
  org_unit_short: string | null;
  is_active: boolean;
  is_emergency_admin: boolean;
  is_ad_user: boolean;
  is_demo_user: boolean;
  role_codes: string[];
  last_login: string | null;
}

export interface UserMe extends UserSummary {
  is_superadmin: boolean;
  managed_org_unit_ids: string[];
  owned_system_ids: string[];
  administered_system_ids: string[];
}

export interface OrganizationalUnit {
  id: string;
  name: string;
  short_name: string;
  parent: string | null;
  parent_name: string | null;
  manager: string | null;
  manager_name: string | null;
  deputies: string[];
  deputies_names: string[];
  ad_ou_dn: string;
  is_active: boolean;
  members_count: number;
}

export interface SystemRole {
  id: string;
  system: string;
  system_name: string;
  code: string;
  name: string;
  description: string;
  is_privileged: boolean;
  is_active: boolean;
}

export interface SystemCatalog {
  id: string;
  code: string;
  name: string;
  description: string;
  category: string;
  owner: string | null;
  owner_name: string | null;
  administrators: string[];
  administrators_names: string[];
  criticality: string;
  approval_rules: string;
  review_frequency_days: number;
  allows_temporary_access: boolean;
  max_temporary_days: number;
  requires_justification: boolean;
  security_requirements: string;
  is_active: boolean;
  roles: SystemRole[];
  active_entitlements_count: number;
}

export interface Decision {
  id: string;
  version_number: number;
  actor_name: string;
  actor_role: string;
  decision: string;
  decision_display: string;
  justification: string;
  status_before: string;
  status_after: string;
  created_at: string;
}

export interface Fulfillment {
  id: string;
  admin_name: string;
  action: string;
  action_display: string;
  account_identifier: string;
  technical_notes: string;
  status_before: string;
  status_after: string;
  created_at: string;
}

export interface RequestItem {
  id: string;
  request: string;
  request_number: string;
  subject_user_name: string;
  org_unit_short: string;
  version_number: number;
  system: string;
  system_code: string;
  system_name: string;
  system_role: string;
  system_role_name: string;
  is_privileged: boolean;
  operation_type: string;
  operation_type_display: string;
  status: string;
  status_display: string;
  valid_from: string | null;
  valid_until: string | null;
  account_identifier: string;
  item_notes: string;
  technical_notes: string;
  approver_name: string | null;
  assigned_admin_name: string | null;
  approved_at: string | null;
  fulfilled_at: string | null;
  decisions: Decision[];
  fulfillments: Fulfillment[];
}

export interface DocumentItem {
  id: string;
  request: string;
  request_number: string;
  subject_name: string;
  version_number: number;
  document_number: string;
  file_size: number;
  sha256_hash: string;
  verification_token: string;
  generated_by_name: string;
  generated_at: string;
}

export interface RequestVersion {
  id: string;
  version_number: number;
  created_by_name: string;
  change_reason: string;
  created_at: string;
  snapshot: Record<string, unknown>;
}

export interface AccessRequest {
  id: string;
  request_number: string;
  request_type: string;
  request_type_display: string;
  aggregate_status: string;
  aggregate_status_display: string;
  current_version: number;
  requester: string;
  requester_name: string;
  subject_user: string;
  subject_user_name: string;
  org_unit: string;
  org_unit_name: string;
  org_unit_short: string;
  subject_position: string;
  justification?: string;
  notes?: string;
  items_count: number;
  documents_count: number;
  created_at: string;
  submitted_at: string | null;
  completed_at: string | null;
  items?: RequestItem[];
  versions?: RequestVersion[];
  documents?: DocumentItem[];
}

export interface EntitlementHistory {
  id: string;
  actor_name: string;
  event_type: string;
  previous_state: Record<string, unknown>;
  new_state: Record<string, unknown>;
  reason: string;
  created_at: string;
}

export interface Entitlement {
  id: string;
  user: string;
  user_username: string;
  user_display_name: string;
  user_is_active: boolean;
  org_unit_name: string | null;
  org_unit_short: string | null;
  system: string;
  system_code: string;
  system_name: string;
  system_role: string;
  system_role_name: string;
  is_privileged: boolean;
  account_identifier: string;
  status: string;
  status_display: string;
  granted_at: string;
  valid_until: string | null;
  grant_basis: string;
  request_number: string | null;
  approved_by_name: string | null;
  fulfilled_by_name: string | null;
  last_reviewed_at: string | null;
  next_review_at: string | null;
  revoked_at: string | null;
  revoke_basis: string;
  needs_verification: boolean;
  history: EntitlementHistory[];
}

export interface AuditEvent {
  id: string;
  actor_username: string;
  action: string;
  object_type: string;
  object_id: string;
  result: string;
  correlation_id: string;
  ip_address: string;
  metadata: Record<string, unknown>;
  prev_hash: string;
  entry_hash: string;
  created_at: string;
}

export interface DashboardData {
  kpis: {
    active_users: number;
    systems_count: number;
    active_entitlements: number;
    pending_approvals: number;
    pending_fulfillments: number;
    expiring_entitlements: number;
    expired_not_revoked: number;
    overdue_reviews: number;
    inactive_with_access: number;
  };
  status_chart: { status: string; label: string; count: number }[];
  alerts: { severity: string; title: string; message: string; target_url: string }[];
  tasks: { id: string; type: string; title: string; subtitle: string; target_url: string }[];
  recent_events: { id: string; action: string; actor: string; object_type: string; result: string; created_at: string }[];
}

export interface NotificationItem {
  id: string;
  event_type: string;
  title: string;
  message: string;
  target_url: string;
  is_read: boolean;
  created_at: string;
}

export interface AppSetting {
  key: string;
  value: Record<string, unknown>;
  description: string;
  updated_at: string;
}
