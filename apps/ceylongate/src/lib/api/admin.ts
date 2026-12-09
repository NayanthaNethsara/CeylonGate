export type Application = {
  id: string;
  partner_name: string;
  requested_scopes: string[];
  contact: string;
  purpose: string;
  agent_card_url: string | null;
  ai_summary: {
    summary?: string;
    suggested_scopes?: string[];
    suggested_rate_limit?: number;
    risk_notes?: string[];
    source?: string;
  };
  status: string;
};

export type PartnerRow = {
  id: string;
  name: string;
  status: string;
  scopes: string[];
  rate_limit_per_min: number;
  calls_today: number;
  fees_month_lkr: number;
};

export type StaffRow = {
  id: string;
  name: string;
  email: string;
  department_id: string;
  office_id: string;
  office: string;
  role: string;
  role_label: string;
  mfa_enabled: boolean;
  status: string;
  last_active_at: string | null;
  invited_at: string;
};

export type RoleTable = {
  roles: { role: string; label: string; description: string }[];
  permissions: { role: string; permission: string; scope_rule: string; qualifier: string | null }[];
  departments: { id: string; name: string }[];
  offices: { id: string; department_id: string; name: string }[];
};

export type PolicyChange = {
  id: string;
  key: string;
  label: string;
  old_value: number;
  new_value: number;
  effective_from: string;
  reason: string;
  proposed_by: string;
  status: string;
  applied: boolean;
  decided_by: string | null;
};

export type Policies = {
  values: {
    key: string;
    label: string;
    unit: string;
    department: string;
    value: number;
    effective_from: string | null;
    scheduled: { change_id: string; value: number; effective_from: string }[];
  }[];
  changes: PolicyChange[];
  eta_rules: { rule_id: string; text: string }[];
};

export type ServiceEntry = {
  service_id: string;
  name: string;
  owner_department: string;
  exposure: string;
  scopes: string[];
  human_decision_rule: string;
  fee_note: string;
  enabled: boolean;
  disabled_reason: string | null;
};

export type Booking = {
  id: string;
  service: "railways" | "wildlife";
  sandbox_ref: string;
  target: string;
  service_date: string;
  partner_id: string | null;
  channel: string;
  units: number;
  status: string;
  created_at: string;
};

export type AuditRow = {
  seq: number;
  ts: string;
  actor_type: string;
  actor_id: string;
  on_behalf_of: string | null;
  action: string;
  resource: string;
  outcome: string;
  details: Record<string, unknown>;
  trace_id: string | null;
};

export type AuditPipelineStep = {
  step: string;
  status: "passed" | "failed" | "skipped";
};

export type AuditTrace = {
  trace_id: string;
  pipeline_steps: AuditPipelineStep[];
  audit_entries: AuditRow[];
  meter_events: {
    id: string;
    partner_id: string | null;
    channel: string;
    service: string;
    action: string;
    fee_lkr: number;
    ref_id: string | null;
    created_at: string;
  }[];
  bookings: Booking[];
  webhook_deliveries: {
    id: string;
    partner_id: string;
    event_type: string;
    status: string;
    status_code: number | null;
    attempt: number;
    delivered_at: string;
  }[];
};

export type ChainReport = {
  ok: boolean;
  entries: number;
  last_hash: string;
  first_broken_seq: number | null;
};

export type SignedAuditBundle = {
  bundle: {
    generated_at: string;
    count: number;
    chain_report: ChainReport;
    entries: (AuditRow & { id: string; prev_hash: string; row_hash: string })[];
  };
  signature: string;
  jwks_url: string;
};

export type AuditorMetrics = {
  revenue_lkr: number;
  partner_calls: number;
  citizen_requests: number;
  refused_calls: number;
  revenue_by_service: Record<string, number>;
  traffic_by_hour: { hour: number; partner: number; citizen: number }[];
  audit_entries: number;
  cases: {
    awaiting_officer: number;
    auto_approved_today: number;
    officer_decisions: number;
    overrides: number;
  };
};

export type ConsentLogRow = {
  id: string;
  created_at: string;
  user_ref: string;
  partner_id: string;
  partner_name: string;
  purpose: string;
  items: string[];
  status: string;
};

export type ImpactByKind = {
  kind: string;
  label: string;
  visits_per_request: number;
  assumption: string;
  completed: number | null;
  trips_avoided: number | null;
};

export type ImpactDecisionTime = {
  kind: string;
  label: string;
  count: number | null;
  median_minutes: number | null;
};

export type ImpactReport = {
  min_count: number;
  generated_at: string;
  office_trips_avoided: {
    total: number | null;
    requests_completed: number | null;
    by_kind: ImpactByKind[];
  };
  time_to_decision: ImpactDecisionTime[];
  one_tap: {
    confirmed: number | null;
    offered: number | null;
    rate: number | null;
  };
  languages: {
    total_chats: number | null;
    sinhala_tamil_chats: number | null;
    sinhala_tamil_share: number | null;
    by_language: {
      si: number | null;
      ta: number | null;
      en: number | null;
    };
  };
  reminders: {
    sent: number | null;
    answered: number | null;
    rate: number | null;
  };
};

export type AssistedReviewRow = {
  id: string;
  staff_id: string;
  staff_name: string;
  department_id: string;
  office_id: string;
  citizen_name: string;
  citizen_user_ref: string;
  verification_method: string;
  in_person_reason: string | null;
  status: string;
  receipt_count: number;
  created_at: string;
};
