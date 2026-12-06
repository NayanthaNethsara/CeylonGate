export type PartnerMe = {
  partner_id: string;
  partner_name: string;
  status: string;
  scopes: string[];
  user_name: string;
  role: string;
};

export type PartnerUsage = {
  bookings: number;
  tasks_completed: number;
  tasks_open: number;
  fees_lkr: number;
};

export type BillingLine = {
  action: string;
  count: number;
  unit_fee_lkr: number;
  total_lkr: number;
};

export type PartnerTask = {
  task_id: string;
  skill: string;
  status: string;
  status_message: string | null;
  created_at: string;
  completed_at: string | null;
};

export type Credential = {
  id: string;
  name: string;
  client_id: string;
  environment: string;
  scopes: string[];
  ip_allowlist: string[];
  expires_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
};

export type Webhook = {
  webhook_url: string | null;
  events: string[];
  agent_card_url: string | null;
  jwks_url: string;
};

export type ConsentView = {
  id: string;
  status: string;
  partner_name: string;
  partner_since: string | null;
  purpose: string;
  lifetime_minutes: number;
  items: { label: string; detail: string; owner: string }[];
  travellers: string[] | null;
  consent_id: string | null;
  expires_at: string | null;
};

export type PartnerServiceEntry = {
  service_id: string;
  name: string;
  exposure: string;
  scopes: string[];
  fee_note: string;
  enabled: boolean;
};

export type WebhookDelivery = {
  id: string;
  event_type: string;
  status_code: number | null;
  status: string;
  attempt: number;
  max_attempts: number;
  next_retry_at: string | null;
  last_error: string | null;
  delivered_at: string;
};

export type PartnerApplicationIn = {
  partner_name: string;
  contact: string;
  requested_scopes: string[];
  purpose: string;
  agent_card_url?: string;
};

export type PartnerApplicationOut = {
  id: string;
  status: string;
};
