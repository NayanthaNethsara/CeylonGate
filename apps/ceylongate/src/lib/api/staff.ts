export type StaffInfo = {
  id: string;
  name: string;
  email: string;
  role: string;
  role_label: string;
  department_id: string;
  department: string;
  office: string;
};

export type Me = {
  kind: "staff" | "citizen";
  staff: StaffInfo | null;
  nic: string | null;
  name: string | null;
  permissions: { permission: string; scope_rule: string; qualifier: string | null }[];
  tools: string[];
};

export type TaskItem = {
  id: string;
  type: string;
  title: string;
  detail: string;
  due_at: string | null;
  link: string;
  dismissible: boolean;
};

export type TeamMember = { name: string; role: string; office: string };

/** A figure on the officer's home page, chosen by the portal for their role. */
export type HomeStatKey =
  | "tasks_waiting"
  | "bookings_today"
  | "active_closures"
  | "refunds_pending"
  | "runs_disrupted_today"
  | "capacity_suggestions"
  | "cases_waiting"
  | "decided_by_policy"
  | "cases_overdue"
  | "partner_applications"
  | "policy_changes";

export type HomeStat = { key: HomeStatKey; value: number; problem: boolean };

export type HomeSummary = {
  team: TeamMember[];
  open_tasks: number;
  stats: HomeStat[];
  notices: string[];
};

export type ParkBlock = {
  block_id: string;
  name: string;
  status: "open" | "closed";
  closed_from: string | null;
  closed_to: string | null;
  reason: string | null;
};

export type ParkSlot = {
  slot_id: string;
  block_id: string;
  block_name: string;
  block_status: "open" | "closed";
  date: string;
  session: string;
  capacity: number;
  citizen_quota: number;
  booked_partner: number;
  booked_citizen: number;
  available_partner: number;
  available_citizen: number;
};

export type ParsedChange = {
  service: "wildlife" | "railways";
  action:
    | "close_block"
    | "open_block"
    | "cancel_run"
    | "restore_run"
    | "delay_run"
    | "add_carriage"
    | "update_fare"
    | "generate_runs"
    | "no_change";
  target: string;
  from_date: string | null;
  to_date: string | null;
  delay_minutes?: number | null;
  seats?: number | null;
  travel_class?: string | null;
  fare_lkr?: number | null;
  days?: number | null;
  reason: string | null;
  interpretation: string;
};

export type StateChangeRecord = {
  id: string;
  conversation_id: string | null;
  raw_text: string;
  language: string;
  /**
   * `replaced`: a later message in the conversation redrafted it.
   * `answered`: the assistant replied without drafting anything.
   */
  status: "draft" | "replaced" | "confirmed" | "cancelled" | "answered";
  changes: ParsedChange[];
  effects: { target: string; total: number; partner: number; citizen: number }[];
  source: string;
  message: string | null;
  /** The assistant's answer, in the language the officer wrote in. */
  reply: string | null;
  warnings: string[];
  /** What the assistant looked up or changed to answer. */
  steps: { tool: string; status: "ok" | "error"; detail: string }[];
  officer_name: string | null;
  created_at: string;
  published_at: string | null;
};

/** One field-update conversation in the officer's history. */
export type FieldConversation = {
  id: string;
  title: string;
  status: StateChangeRecord["status"];
  messages: number;
  started_at: string;
  updated_at: string;
};

export type CaseSummary = {
  id: string;
  a2a_task_id: string;
  skill: string;
  state: string;
  partner_id: string;
  partner_name: string;
  travellers: number;
  flagged: number;
  first_flag: string | null;
  recommendation: string | null;
  override: boolean | null;
  sla_due_at: string | null;
  sla_status?: "ok" | "due_soon" | "breached" | "none";
  created_at: string;
};

export type CaseDetail = {
  summary: CaseSummary;
  request: Record<string, unknown>;
  brief: {
    summary?: string;
    recommendation?: string;
    reasoning?: string;
    confidence?: string;
    suggested_start_time?: string;
    suggested_question?: string | null;
    flags?: { rule_id: string; finding: string; why_it_matters: string }[];
    evidence_checked?: string[];
  };
  decision: string | null;
  decided_by: string | null;
  decision_note: string | null;
  override: boolean | null;
  officer_question: string | null;
  trace_id: string | null;
  timeline: {
    ts: string;
    from_state: string | null;
    to_state: string;
    actor: string;
    note: string;
  }[];
  travellers: {
    token: string;
    label: string;
    flags: { rule_id: string; severity: string; evidence: string }[];
    decision: string | null;
    eta_no: string | null;
    record: {
      name: string;
      nationality: string;
      passport: string;
      passport_valid_until: string;
      previous_records: { name: string; entry_date: string; compliant: boolean }[];
    };
  }[];
};

export type Suggestion = {
  id: string;
  target: string;
  evidence: {
    run_id: string;
    train: string;
    date: string;
    depart_time: string;
    class: string;
    load_factor: number;
    capacity: number;
    seats_for_citizens: number;
    seats_for_partners: number;
    carriage_seats: number;
  };
  ai_text: string;
  status: string;
  created_at: string;
};

export type TrainStatus = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  depart_time: string;
  status: "running" | "cancelled";
  cancelled_dates: string[];
  cancel_reason: string | null;
};

export type TrainOption = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  depart_time: string;
};

export type LoadPoint = {
  date: string;
  run_id: string;
  load_factor: number;
  available_partner: number;
  available_citizen: number;
  fare_lkr: number;
  capacity: number;
  carriages: number;
  booked_partner: number;
  booked_citizen: number;
  status?: string;
  delay_minutes?: number;
  platform?: string | null;
  cancel_reason?: string | null;
};

export type LoadForecast = {
  train_no: string;
  travel_class: string;
  threshold: number;
  spare_carriages: number;
  trains: TrainOption[];
  points: LoadPoint[];
};

export type RailwaysSummary = {
  active_trains: number;
  total_trains: number;
  runs_today: number;
  delayed_runs: number;
  cancelled_runs: number;
  bookings_total: number;
  bookings_checked_in: number;
  bookings_by_channel: Record<string, number>;
  fare_revenue_lkr: number;
};

export type SupervisorTrain = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops: string[];
  depart_time: string;
  arrive_time: string;
  classes: string[];
  fares_lkr: Record<string, number>;
  active: boolean;
  status: "running" | "delayed" | "cancelled";
  cancelled_dates: string[];
  cancel_reason: string | null;
};

export type TrainCreateIn = {
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops?: string[];
  depart_time: string;
  arrive_time: string;
  classes: string[];
  fares_lkr?: Record<string, number>;
};

export type TrainUpdateIn = {
  name?: string;
  origin?: string;
  destination?: string;
  stops?: string[];
  depart_time?: string;
  arrive_time?: string;
  fares_lkr?: Record<string, number>;
};

export type RailBookingRow = {
  pnr: string;
  run_id: string;
  train_no: string;
  train_name: string;
  origin: string;
  destination: string;
  date: string;
  travel_class: string;
  seats: number;
  coach: string;
  seat_numbers: string[];
  fare_lkr: number;
  channel: string;
  status: string;
  checked_in_at: string | null;
  created_at: string;
};

/** A case that now waits on this officer (`GET /me/notifications`). */
/** The bookings a closure, cancellation or delay would reach, by channel. */
export type ChangeEffect = { total: number; partner: number; citizen: number };

export type StaffNotification = {
  id: string;
  kind: "new" | "answered" | "escalated" | "overdue" | "refund_requested" | "counter_update";
  title: string;
  body: string;
  case_id: string | null;
  link: string | null;
  unread: boolean;
  created_at: string;
};

export type AssistedReceipt = {
  receipt_id: string;
  reference: string;
  status: string;
  officer_name: string;
  office_id: string;
  citizen_name: string;
  issued_at: string;
};

export type AssistedSessionView = {
  /** The fixed counter code while no SMS gateway exists (development only). */
  demo_code?: string | null;
  id: string;
  staff_id: string;
  citizen_name: string | null;
  verification_method: "sms_otp" | "nic_in_person";
  flagged_for_review: boolean;
  in_person_reason: string | null;
  status: "pending_otp" | "active" | "expired" | "ended";
  chat_session_id: string | null;
  chat: {
    session_id: string;
    language: "si" | "ta" | "en";
    summary: string;
    messages: {
      id: number;
      role: "user" | "assistant" | "system";
      content: string;
      tool_trace: {
        name: string;
        kind: "a2a" | "mcp_resource" | "mcp_tool" | "proposal";
        status?: "ok" | "error";
      }[];
      created_at: string;
    }[];
    pending: { id: string; tool: string; summary: string }[];
  } | null;
  receipts: AssistedReceipt[];
  remaining_seconds: number;
  created_at: string;
  verified_at: string | null;
  expires_at: string;
  ended_at: string | null;
};
