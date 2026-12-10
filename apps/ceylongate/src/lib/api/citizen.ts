export type ProtocolTraceItem = {
  name: string;
  kind: "a2a" | "mcp_resource" | "mcp_tool" | "proposal" | "workflow";
  status?: "ok" | "error";
};

export type PendingBooking = { id: string; tool: string; summary: string };

export type CitizenReply = {
  reply: string;
  session_id: string;
  tool_trace: ProtocolTraceItem[];
  pending: PendingBooking[];
};

export type CitizenVoiceTranscript = {
  transcript: string;
  detected_language: "si" | "ta" | "en";
};

export type CitizenVoiceAudio = {
  audio_base64: string;
  mime_type: string;
  provider: string;
};

export type ConfirmedBooking = {
  status?: string;
  fee_lkr?: number;
  pnr?: string;
  permit_no?: string;
  task_id?: string;
  state?: string;
  message?: string;
  outcome?: { permit_nos?: string[]; start_time?: string } | null;
};

export type CitizenCompanion = {
  name: string;
  nic_no: string;
  relation: string;
};

export type CitizenAlert = {
  alert_id: string;
  nic_no: string;
  department: string;
  severity: "info" | "warning" | "urgent" | string;
  title: string;
  message: string;
  ref: string | null;
  acknowledged: boolean;
  created_at: string;
};

export type CitizenProfile = {
  nic: string;
  name: string;
  preferred_language: string;
  companions: CitizenCompanion[];
};

export type CitizenTrainRun = {
  run_id: string;
  train_no: string;
  name: string;
  origin: string;
  destination: string;
  stops: string[];
  date: string;
  depart_time: string;
  arrive_time: string;
  class: string;
  fare_lkr: number;
  status: string;
  delay_minutes: number;
  platform: string | null;
  cancel_reason: string | null;
  available_for_you: number;
  enough_for_party: boolean;
};

export type CitizenPark = {
  park_id: string;
  name: string;
  district: string;
  entry_fee_citizen_lkr: number;
  entry_fee_foreign_lkr: number;
  jeep_fee_lkr: number;
  highlights: string[];
};

export type CitizenSafariSlot = {
  slot_id: string;
  block_id: string;
  block_name: string;
  block_status: string;
  date: string;
  session: string;
  available_for_you: number;
};

export type CitizenGroupSafariRequest = {
  task_id: string;
  state: string;
  status_message: string;
  start_time: string | null;
  permit_nos: string[];
  created_at: string | null;
  completed_at: string | null;
};

/** A request that waits on a warden or on the citizen (`GET /citizen/requests`). */
export type CitizenRequest = {
  id: string;
  kind: "group_permit" | "refund";
  ref: string;
  title: string;
  state: string;
  waiting_on: "officer" | "citizen" | "none";
  status_message: string;
  detail: Record<string, unknown>;
  /** The latest update, in the language the citizen used when they sent the request. */
  note: string | null;
  unread: boolean;
  /** The chat the request was sent from, where its updates and choices appear. */
  chat_id: string | null;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
};

export type CitizenManualBookResult = {
  ref: string;
  booking_id: string;
  pnr?: string;
  permit_no?: string;
  run_id?: string;
  slot_id?: string;
  seats?: number;
  coach?: string | null;
  seat_numbers?: string[];
  pax?: number;
  fare_lkr?: number;
  fee_lkr?: number;
  status: string;
};

export type CitizenSessionMessage = {
  id: number;
  role: "user" | "assistant" | "system";
  content: string;
  tool_trace: ProtocolTraceItem[];
  created_at: string;
};

export type CitizenSessionSummary = {
  session_id: string;
  title: string;
  language: "si" | "ta" | "en";
  last_seen_at: string;
  created_at: string;
};

export type CitizenSessionView = {
  session_id: string;
  language: "si" | "ta" | "en";
  summary: string;
  messages: CitizenSessionMessage[];
  pending: PendingBooking[];
};

export type CitizenNotification = {
  id: string;
  channel: "email" | "sms";
  recipient_label: string;
  subject: string;
  body: string;
  event_type: string;
  ref_id: string | null;
  created_at: string;
};

export type DataLogEntry = {
  seq: number;
  ts: string;
  action: string;
  what: string;
  outcome: "done" | "refused";
  refusal_code: string | null;
  actor_kind: "you" | "business" | "officer" | "system";
  actor_name: string | null;
  department: "railways" | "wildlife" | "immigration" | "ceylongate";
  reference: string | null;
};
export type DataLogPage = { entries: DataLogEntry[]; next_before: number | null };
export type DataLogActorFilter = "all" | "you" | "business" | "government";
