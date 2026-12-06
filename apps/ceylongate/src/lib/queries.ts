import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  gatewayApi,
  portal,
  PORTAL_URL,
  type Application,
  type AuditorMetrics,
  type AuditRow,
  type AuditTrace,
  type BillingLine,
  type Booking,
  type CaseDetail,
  type CaseSummary,
  type ChainReport,
  type CitizenAlert,
  type CitizenGroupSafariRequest,
  type CitizenManualBookResult,
  type CitizenNotification,
  type CitizenPark,
  type CitizenProfile,
  type CitizenReply,
  type CitizenSafariSlot,
  type CitizenSessionSummary,
  type CitizenSessionView,
  type CitizenTrainRun,
  type CitizenVoiceTranscript,
  type ConfirmedBooking,
  type ConsentLogRow,
  type ConsentView,
  type Credential,
  type DataLogEntry,
  type HomeSummary,
  type LoadForecast,
  type Me,
  type ParkBlock,
  type ParkSlot,
  type TrainStatus,
  type ParsedChange,
  type PartnerApplicationIn,
  type PartnerApplicationOut,
  type PartnerMe,
  type PartnerRow,
  type PartnerServiceEntry,
  type PartnerTask,
  type PartnerUsage,
  type Policies,
  type PolicyChange,
  type RailBookingRow,
  type RailwaysSummary,
  type RoleTable,
  type ServiceEntry,
  type SignedAuditBundle,
  type StaffRow,
  type StateChangeRecord,
  type Suggestion,
  type SupervisorTrain,
  type TaskItem,
  type TrainCreateIn,
  type TrainUpdateIn,
  type Webhook,
  type WebhookDelivery,
} from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";
import { resolveSessionIdentity } from "@/lib/session";

const REFRESH_MS = 15_000;
type Target = "portal" | "gateway";

export function useAccessToken(): string | null {
  return useStoredAuth()?.accessToken ?? null;
}

export function useIdToken(): string | null {
  return useStoredAuth()?.idToken ?? null;
}

export function useSessionIdentity() {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useQuery({
    queryKey: ["session-identity", token, idToken],
    queryFn: () => resolveSessionIdentity(token ?? "", idToken),
    enabled: Boolean(token),
    retry: false,
    staleTime: 30_000,
  });
}

function call<T>(
  target: Target,
  path: string,
  token: string | null,
  idToken: string | null,
  method?: string,
  body?: unknown,
) {
  const options = { token, idToken: target === "portal" ? idToken : undefined, method, body };
  return target === "portal" ? portal<T>(path, options) : gatewayApi<T>(path, options);
}

function useApi<T>(key: unknown[], path: string | null, target: Target = "portal") {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useQuery({
    queryKey: [target, ...key, token, target === "portal" ? idToken : null],
    queryFn: () => call<T>(target, path ?? "", token, idToken),
    enabled: Boolean(token && path),
    refetchInterval: REFRESH_MS,
  });
}

function useAction<TInput, TResult = unknown>(
  build: (input: TInput) => { path: string; body?: unknown; method?: string },
  refresh: string[],
  target: Target = "portal",
) {
  const token = useAccessToken();
  const idToken = useIdToken();
  const client = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => {
      const { path, body, method } = build(input);
      return call<TResult>(target, path, token, idToken, method ?? "POST", body);
    },
    onSuccess: () =>
      Promise.all(refresh.map((key) => client.invalidateQueries({ queryKey: [target, key] }))),
  });
}

export const useMe = () => useApi<Me>(["me"], "/me");
export const useTasks = () => useApi<TaskItem[]>(["tasks"], "/tasks");
export function useMarkTaskDone() {
  const token = useAccessToken();
  const idToken = useIdToken();
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ id }: { id: string }) =>
      portal<TaskItem[]>(`/tasks/${encodeURIComponent(id)}/done`, {
        token,
        idToken,
        method: "POST",
      }),
    onSuccess: (tasks) => {
      client.setQueryData(["portal", "tasks", token, idToken], tasks);
      return client.invalidateQueries({ queryKey: ["portal", "summary"] });
    },
  });
}
export const useHomeSummary = () => useApi<HomeSummary>(["summary"], "/home/summary");
export const useParkStatus = (enabled = true) =>
  useApi<ParkBlock[]>(["park"], enabled ? "/command-box/park-status" : null);
export const useParkSlots = (date: string, enabled = true) =>
  useApi<ParkSlot[]>(
    ["park-slots", date],
    enabled ? `/command-box/park-slots?date=${encodeURIComponent(date)}` : null,
  );
export const useTrainStatus = (enabled = true) =>
  useApi<TrainStatus[]>(["train-status"], enabled ? "/command-box/train-status" : null);
export const useCommandHistory = () =>
  useApi<StateChangeRecord[]>(["command-history"], "/command-box/history");

export const useInterpret = () =>
  useAction<{ text: string; language: string }, StateChangeRecord>(
    (body) => ({ path: "/command-box/interpret", body }),
    [],
  );
export const useConfirmChange = () =>
  useAction<{ id: string; changes?: ParsedChange[] }, StateChangeRecord>(
    ({ id, changes }) => ({
      path: `/command-box/${id}/confirm`,
      body: changes ? { changes } : {},
    }),
    ["park", "park-slots", "train-status", "load", "command-history", "tasks", "summary"],
  );
export const useSetBlockStatus = () =>
  useAction<
    {
      blockId: string;
      status: "open" | "closed";
      from_date?: string | null;
      to_date?: string | null;
      reason?: string | null;
    },
    {
      block: ParkBlock;
      affected?: { total: number; partner: number; citizen: number } | null;
    }
  >(
    ({ blockId, ...body }) => ({ path: `/command-box/blocks/${blockId}/status`, body }),
    ["park", "park-slots", "command-history", "tasks", "summary"],
  );
export const useCancelChange = () =>
  useAction<{ id: string }, StateChangeRecord>(
    ({ id }) => ({ path: `/command-box/${id}/cancel` }),
    [],
  );

export const useCases = (state: string | null = "awaiting_officer") =>
  useApi<CaseSummary[]>(
    ["cases", state],
    `/workbench/cases${state ? `?state=${state}` : "?state="}`,
  );
export const useCase = (id: string | null) =>
  useApi<CaseDetail>(["case", id], id ? `/workbench/cases/${id}` : null);
export const useWorkbenchStats = () =>
  useApi<{
    auto_approved_today: number;
    awaiting_officer: number;
    sla_breached?: number;
    sla_due_soon?: number;
  }>(["wb-stats"], "/workbench/stats");
export const useDecideCase = () =>
  useAction<
    { id: string; decision: string; note?: string; start_time?: string; travellers?: string[] },
    CaseDetail
  >(
    ({ id, ...body }) => ({ path: `/workbench/cases/${id}/decision`, body }),
    ["cases", "case", "tasks", "summary"],
  );
export const useRequestInfo = () =>
  useAction<{ id: string; question: string }, CaseDetail>(
    ({ id, question }) => ({ path: `/workbench/cases/${id}/request-info`, body: { question } }),
    ["cases", "case", "tasks"],
  );
export const useRefunds = (enabled: boolean) =>
  useApi<{ refund_id: string; permit_no: string; reason: string }[]>(
    ["refunds"],
    enabled ? "/workbench/refunds" : null,
  );
export const useApproveRefunds = () =>
  useAction<{ refund_ids: string[] }>(
    (body) => ({ path: "/workbench/refunds/approve", body }),
    ["refunds", "tasks"],
  );

export const useSuggestions = () =>
  useApi<Suggestion[]>(["suggestions"], "/supervisor/suggestions");
export const useLoad = (trainNo = "1005", travelClass = "second") =>
  useApi<LoadForecast>(
    ["load", trainNo, travelClass],
    `/supervisor/load?${new URLSearchParams({ train_no: trainNo, travel_class: travelClass }).toString()}`,
  );
export const useRailwaysSummary = () =>
  useApi<RailwaysSummary>(["railways-summary"], "/railways/summary");
export const useSupervisorTrains = () =>
  useApi<SupervisorTrain[]>(["supervisor-trains"], "/railways/trains");
export function useSupervisorBookings(filters: { trainNo: string; status: string; pnr: string }) {
  const params = new URLSearchParams();
  if (filters.trainNo && filters.trainNo !== "all") params.set("train_no", filters.trainNo);
  if (filters.status && filters.status !== "all") params.set("status", filters.status);
  if (filters.pnr.trim()) params.set("pnr", filters.pnr.trim());
  const qs = params.toString();
  return useApi<RailBookingRow[]>(
    ["supervisor-bookings", filters.trainNo, filters.status, filters.pnr.trim()],
    qs ? `/railways/bookings?${qs}` : "/railways/bookings",
  );
}
export const useDecideSuggestion = () =>
  useAction<{ id: string; decision: "approve" | "decline" }>(
    ({ id, decision }) => ({ path: `/supervisor/suggestions/${id}/${decision}` }),
    ["suggestions", "load", "tasks"],
  );
export const useScan = () =>
  useAction<void, string[]>(() => ({ path: "/supervisor/scan" }), ["suggestions", "tasks"]);
export const useCreateTrain = () =>
  useAction<TrainCreateIn, SupervisorTrain>(
    (body) => ({ path: "/railways/trains", body }),
    ["supervisor-trains", "load", "train-status", "railways-summary"],
  );
export const useUpdateTrain = () =>
  useAction<{ trainNo: string } & TrainUpdateIn>(
    ({ trainNo, ...body }) => ({ path: `/railways/trains/${trainNo}`, body, method: "PATCH" }),
    ["supervisor-trains", "load", "train-status", "railways-summary"],
  );
export const useRetireTrain = () =>
  useAction<{ trainNo: string }>(
    ({ trainNo }) => ({ path: `/railways/trains/${trainNo}`, method: "DELETE" }),
    ["supervisor-trains", "load", "train-status", "railways-summary"],
  );
export const useGenerateRuns = () =>
  useAction<{ train_no?: string; date_from: string; date_to: string }, { created: number }>(
    (body) => ({ path: "/railways/runs/generate", body }),
    ["load", "supervisor-trains", "railways-summary"],
  );
export const useSetTrainStatus = () =>
  useAction<{
    trainNo: string;
    status: "running" | "delayed" | "cancelled";
    date_from: string;
    date_to: string;
    delay_minutes?: number;
    reason?: string;
  }>(
    ({ trainNo, ...body }) => ({ path: `/railways/trains/${trainNo}/status`, body }),
    ["supervisor-trains", "load", "train-status", "railways-summary", "tasks", "summary"],
  );
export const useAddCarriage = () =>
  useAction<{ runId: string; seats?: number }>(
    ({ runId, seats = 60 }) => ({ path: `/railways/runs/${runId}/carriages`, body: { seats } }),
    ["load", "suggestions", "tasks", "summary"],
  );
export const useCreateCounterBooking = () =>
  useAction<
    { run_id: string; seats: number; passenger_ref?: string },
    { pnr: string; coach: string; seat_numbers: string[]; fare_lkr: number }
  >(
    (body) => ({ path: "/railways/bookings", body }),
    ["supervisor-bookings", "load", "railways-summary", "summary"],
  );
export const useCheckinRailBooking = () =>
  useAction<{ pnr: string }>(
    ({ pnr }) => ({ path: `/railways/bookings/${pnr}/check-in` }),
    ["supervisor-bookings", "railways-summary"],
  );
export const useCancelRailBooking = () =>
  useAction<{ pnr: string }>(
    ({ pnr }) => ({ path: `/railways/bookings/${pnr}/cancel` }),
    ["supervisor-bookings", "load", "railways-summary", "summary"],
  );

export const useApplications = () => useApi<Application[]>(["applications"], "/admin/applications");
export const useApproveApplication = () =>
  useAction<{ id: string; scopes: string[]; rate_limit_per_min: number; agent_card_url?: string }>(
    ({ id, ...body }) => ({ path: `/admin/applications/${id}/approve`, body }),
    ["applications", "partners"],
  );
export const useRejectApplication = () =>
  useAction<{ id: string; note: string }>(
    ({ id, note }) => ({ path: `/admin/applications/${id}/reject`, body: { note } }),
    ["applications"],
  );
export const usePartners = () => useApi<PartnerRow[]>(["partners"], "/admin/partners");
export const usePartnerAccess = () =>
  useAction<{ id: string; action: "revoke" | "reinstate" }>(
    ({ id, action }) => ({ path: `/admin/partners/${id}/${action}` }),
    ["partners"],
  );

export const useStaffList = (department: string, search: string) => {
  const params = new URLSearchParams();
  if (department !== "all") params.set("department", department);
  if (search) params.set("search", search);
  return useApi<StaffRow[]>(["staff", department, search], `/admin/staff?${params.toString()}`);
};
export const useRoles = () => useApi<RoleTable>(["roles"], "/admin/roles");
export const useInviteStaff = () =>
  useAction<{ name: string; email: string; office_id: string; role: string }, StaffRow>(
    (body) => ({ path: "/admin/staff", body }),
    ["staff"],
  );
export const useUpdateStaff = () =>
  useAction<{ id: string; status?: string; role?: string; office_id?: string }, StaffRow>(
    ({ id, ...body }) => ({ path: `/admin/staff/${id}`, body, method: "PATCH" }),
    ["staff"],
  );

export const usePolicies = () => useApi<Policies>(["policies"], "/admin/policies");
export const useProposeChange = () =>
  useAction<
    { key: string; new_value: number; effective_from: string; reason: string },
    PolicyChange
  >((body) => ({ path: "/admin/policies/changes", body }), ["policies"]);
export const useDecideChange = () =>
  useAction<{ id: string; decision: "approve" | "send-back" }>(
    ({ id, decision }) => ({ path: `/admin/policies/changes/${id}/${decision}` }),
    ["policies", "tasks"],
  );
export const useServices = () => useApi<ServiceEntry[]>(["services"], "/admin/services");
export const useSwitchService = () =>
  useAction<{ id: string; state: "enable" | "disable"; reason: string }>(
    ({ id, state, reason }) => ({ path: `/admin/services/${id}/${state}`, body: { reason } }),
    ["services"],
  );

export const useAuditorMetrics = (period: string) =>
  useApi<AuditorMetrics>(["metrics", period], `/auditor/metrics?period=${period}`);
export const useAudit = () => useApi<AuditRow[]>(["audit"], "/auditor/audit?limit=15");
export const useRefusals = () => useApi<AuditRow[]>(["refusals"], "/auditor/refusals?limit=10");
export const useVerify = () => useApi<ChainReport>(["verify"], "/auditor/verify");
export const useAuditTrace = (traceId: string | null) =>
  useApi<AuditTrace>(["audit-trace", traceId ?? ""], traceId ? `/auditor/trace/${traceId}` : null);
export const useExportAuditBundle = () => {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useMutation({
    mutationFn: (params?: { refusedOnly?: boolean; limit?: number }) => {
      const qs = new URLSearchParams();
      if (params?.limit) qs.set("limit", String(params.limit));
      if (params?.refusedOnly) qs.set("refused_only", "true");
      const query = qs.toString();
      return portal<SignedAuditBundle>(query ? `/auditor/export?${query}` : "/auditor/export", {
        token,
        idToken,
      });
    },
  });
};
export const useConsentLog = () => useApi<ConsentLogRow[]>(["consents"], "/auditor/consents");
export const useOverrides = () => useApi<CaseSummary[]>(["overrides"], "/auditor/overrides");
export const useLiveTasks = () => useApi<CaseSummary[]>(["live-tasks"], "/auditor/tasks");
export const useRecords = () => useApi<Booking[]>(["records"], "/auditor/records");

export const useCitizenTurn = () =>
  useAction<{ message: string; language: string; session_id?: string }, CitizenReply>(
    (body) => ({ path: "/citizen/turn", body }),
    ["citizen-bookings", "citizen-notifications", "citizen-sessions"],
  );
export const useTranscribeCitizenVoice = () =>
  useAction<
    { audio_base64: string; mime_type: string; language: "si" | "ta" | "en" },
    CitizenVoiceTranscript
  >((body) => ({ path: "/citizen/voice/transcribe", body }), []);
export const useCitizenSessions = () =>
  useApi<CitizenSessionSummary[]>(["citizen-sessions"], "/citizen/sessions");
export const useCitizenSession = (sessionId?: string) =>
  useApi<CitizenSessionView>(
    ["citizen-session", sessionId ?? ""],
    sessionId ? `/citizen/sessions/${sessionId}` : null,
  );
export const useDeleteCitizenSession = () =>
  useAction<{ sessionId: string }>(
    ({ sessionId }) => ({ path: `/citizen/sessions/${sessionId}`, method: "DELETE" }),
    ["citizen-sessions"],
  );
export const useCitizenNotifications = () =>
  useApi<CitizenNotification[]>(["citizen-notifications"], "/citizen/notifications");
export const useConfirmPending = () =>
  useAction<{ sessionId: string; bookingId: string }, ConfirmedBooking>(
    ({ sessionId, bookingId }) => ({
      path: `/citizen/sessions/${sessionId}/pending/${bookingId}/confirm`,
    }),
    ["citizen-bookings", "data-log", "citizen-notifications", "citizen-session"],
  );
export const useCancelPending = () =>
  useAction<{ sessionId: string; bookingId: string }>(
    ({ sessionId, bookingId }) => ({
      path: `/citizen/sessions/${sessionId}/pending/${bookingId}/cancel`,
    }),
    [],
  );
export const useCitizenProfile = () => useApi<CitizenProfile>(["citizen-profile"], "/citizen/me");
export const useUpdateCitizenPreferences = () =>
  useAction<{ preferred_language: "si" | "ta" | "en" }, CitizenProfile>(
    (body) => ({ path: "/citizen/me", method: "PATCH", body }),
    ["citizen-profile"],
  );
export const useAddCitizenCompanion = () =>
  useAction<{ name: string; nic_no: string; relation: string }, CitizenProfile>(
    (body) => ({ path: "/citizen/companions", body }),
    ["citizen-profile"],
  );
export const useSearchCitizenTrains = (params: {
  origin?: string;
  destination?: string;
  date?: string;
  pax?: number;
  travelClass?: string;
  enabled?: boolean;
}) => {
  const qs = new URLSearchParams();
  if (params.origin?.trim()) qs.set("origin", params.origin.trim());
  if (params.destination?.trim()) qs.set("destination", params.destination.trim());
  if (params.date) qs.set("date", params.date);
  if (params.pax) qs.set("pax", String(params.pax));
  if (params.travelClass && params.travelClass !== "all") qs.set("class", params.travelClass);
  const query = qs.toString();
  return useApi<CitizenTrainRun[]>(
    [
      "citizen-trains",
      params.origin ?? "",
      params.destination ?? "",
      params.date ?? "",
      params.pax ?? 1,
      params.travelClass ?? "",
    ],
    params.enabled === false ? null : `/citizen/trains/search?${query}`,
  );
};
export const useBookCitizenTrain = () =>
  useAction<{ run_id: string; people: number; companion_nics?: string[] }, CitizenManualBookResult>(
    (body) => ({ path: "/citizen/trains/book", body }),
    ["citizen-bookings", "citizen-trains", "data-log"],
  );
export const useCitizenParks = () => useApi<CitizenPark[]>(["citizen-parks"], "/citizen/parks");
export const useSearchCitizenSlots = (params: {
  park: string;
  date: string;
  block?: string;
  enabled?: boolean;
}) => {
  const qs = new URLSearchParams({ park: params.park, date: params.date });
  if (params.block?.trim()) qs.set("block", params.block.trim());
  return useApi<CitizenSafariSlot[]>(
    ["citizen-slots", params.park, params.date, params.block ?? ""],
    params.enabled === false || !params.date ? null : `/citizen/wildlife/slots?${qs.toString()}`,
  );
};
export const useBookCitizenSafari = () =>
  useAction<
    { slot_id: string; people: number; companion_nics?: string[] },
    CitizenManualBookResult
  >(
    (body) => ({ path: "/citizen/wildlife/book", body }),
    ["citizen-bookings", "citizen-slots", "data-log"],
  );
export const useCitizenParkBlocks = (park: string) =>
  useApi<ParkBlock[]>(["citizen-park-blocks", park], `/citizen/parks/${park}/status`);
export const useCitizenGroupRequests = () =>
  useApi<CitizenGroupSafariRequest[]>(
    ["citizen-group-requests"],
    "/citizen/wildlife/group-requests",
  );
export const useSubmitGroupSafariRequest = () =>
  useAction<
    { block_id: string; date: string; jeeps: number; preferred_start: string },
    ConfirmedBooking
  >(
    (body) => ({ path: "/citizen/wildlife/group-requests", body }),
    ["citizen-group-requests", "citizen-notifications", "data-log"],
  );
export const useReplyGroupSafariRequest = () =>
  useAction<{ taskId: string; accept: boolean }, ConfirmedBooking>(
    ({ taskId, accept }) => ({
      path: `/citizen/wildlife/group-requests/${taskId}/reply`,
      body: { accept },
    }),
    ["citizen-group-requests", "citizen-bookings", "citizen-notifications", "data-log"],
  );
export const useCitizenAlerts = () => useApi<CitizenAlert[]>(["citizen-alerts"], "/citizen/alerts");
export const useAcknowledgeCitizenAlert = () =>
  useAction<{ alertId: string }, CitizenAlert>(
    ({ alertId }) => ({ path: `/citizen/alerts/${alertId}/ack` }),
    ["citizen-alerts"],
  );
export const useCitizenParkStatus = () =>
  useApi<ParkBlock[]>(["citizen-park"], "/citizen/park-status");
export const useCitizenBookings = () =>
  useApi<Booking[]>(["citizen-bookings"], "/citizen/bookings");
export const useRebookCitizenTrain = () =>
  useAction<{ bookingId: string; new_run_id: string }, CitizenManualBookResult>(
    ({ bookingId, new_run_id }) => ({
      path: `/citizen/bookings/${bookingId}/rebook`,
      body: { new_run_id },
    }),
    ["citizen-bookings", "citizen-trains", "data-log"],
  );
export const useRescheduleCitizenSafari = () =>
  useAction<{ bookingId: string; new_slot_id: string }, CitizenManualBookResult>(
    ({ bookingId, new_slot_id }) => ({
      path: `/citizen/bookings/${bookingId}/reschedule`,
      body: { new_slot_id },
    }),
    ["citizen-bookings", "citizen-slots", "data-log"],
  );
export const useCancelBooking = () =>
  useAction<{ id: string }>(
    ({ id }) => ({ path: `/citizen/bookings/${id}/cancel` }),
    ["citizen-bookings", "data-log"],
  );
export const useRequestClosureRefund = () =>
  useAction<{ id: string }>(
    ({ id }) => ({ path: `/citizen/bookings/${id}/decline-alternative` }),
    ["citizen-bookings", "data-log"],
  );
export const useDataLog = () => useApi<DataLogEntry[]>(["data-log"], "/citizen/data-log");
export const useCitizenConsents = () =>
  useApi<ConsentLogRow[]>(["citizen-consents"], "/citizen/consents");
export const useWithdrawConsent = () =>
  useAction<{ id: string }>(
    ({ id }) => ({ path: `/citizen/consents/${id}/withdraw` }),
    ["citizen-consents", "data-log"],
  );
export const useWithdrawAllConsents = () =>
  useAction<void, { revoked_count: number; consent_ids: string[] }>(
    () => ({ path: "/citizen/consents/withdraw-all" }),
    ["citizen-consents", "data-log"],
  );

export const usePartnerMe = () => useApi<PartnerMe>(["partner-me"], "/partner/me", "gateway");
export const usePartnerUsage = () => useApi<PartnerUsage>(["usage"], "/partner/usage", "gateway");
export const usePartnerBilling = () =>
  useApi<BillingLine[]>(["billing"], "/partner/billing", "gateway");
export const usePartnerTasks = () =>
  useApi<PartnerTask[]>(["partner-tasks"], "/partner/tasks", "gateway");
export const usePartnerServices = () =>
  useApi<PartnerServiceEntry[]>(["partner-services"], "/partner/services", "gateway");
export const useCredentials = () =>
  useApi<Credential[]>(["credentials"], "/partner/credentials", "gateway");
export const useWebhook = () => useApi<Webhook>(["webhook"], "/partner/webhook", "gateway");
export const useWebhookDeliveries = () =>
  useApi<WebhookDelivery[]>(["webhook-deliveries"], "/partner/webhook/deliveries", "gateway");
export const useUpdateWebhook = () =>
  useAction<{ webhook_url: string; events: string[] }, Webhook>(
    (body) => ({ path: "/partner/webhook", method: "PUT", body }),
    ["webhook"],
    "gateway",
  );
export const useKeyActivity = () =>
  useApi<{ ts: string; action: string; resource: string }[]>(
    ["activity"],
    "/partner/activity",
    "gateway",
  );
export const useCreateCredential = () =>
  useAction<
    {
      name: string;
      scopes: string[];
      environment: string;
      expires_in_days: number;
      ip_allowlist: string[];
    },
    { credential: Credential; client_secret: string }
  >((body) => ({ path: "/partner/credentials", body }), ["credentials", "activity"], "gateway");
export const useCredentialAction = () =>
  useAction<
    { id: string; action: "rotate" | "revoke" },
    { credential: Credential; client_secret?: string }
  >(
    ({ id, action }) => ({ path: `/partner/credentials/${id}/${action}` }),
    ["credentials", "activity"],
    "gateway",
  );
export const useTestWebhook = () =>
  useAction<void, WebhookDelivery>(
    () => ({ path: "/partner/webhook/test" }),
    ["webhook-deliveries"],
    "gateway",
  );
export const useRetryWebhookDelivery = () =>
  useAction<{ id: string }, WebhookDelivery>(
    ({ id }) => ({ path: `/partner/webhook/deliveries/${id}/retry` }),
    ["webhook-deliveries"],
    "gateway",
  );

export const useApplyPartner = () =>
  useMutation({
    mutationFn: (body: PartnerApplicationIn) =>
      gatewayApi<PartnerApplicationOut>("/partners/applications", { body }),
  });

export const useConsentRequest = (id: string | undefined) =>
  useApi<ConsentView>(["consent", id], id ? `/consents/requests/${id}` : null, "gateway");
export const useAnswerConsent = () =>
  useAction<{ id: string; answer: "approve" | "deny" }, ConsentView>(
    ({ id, answer }) => ({ path: `/consents/requests/${id}/${answer}` }),
    ["consent"],
    "gateway",
  );

const EVENT_INVALIDATIONS: Record<string, string[]> = {
  "task.done": ["tasks", "summary"],
  "state.changed": [
    "park",
    "park-slots",
    "train-status",
    "supervisor-trains",
    "command-history",
    "tasks",
    "summary",
    "load",
  ],
  "case.updated": [
    "cases",
    "case",
    "tasks",
    "summary",
    "wb-stats",
    "live-tasks",
    "overrides",
    "metrics",
  ],
  "suggestion.created": ["suggestions", "load", "tasks", "summary"],
  "suggestion.decided": ["suggestions", "load", "tasks", "summary"],
  "partner.applied": ["applications", "partners", "tasks"],
  "partner.approved": ["applications", "partners", "tasks", "consents"],
  "partner.revoked": ["applications", "partners", "tasks", "consents"],
  "policy.proposed": ["policies", "tasks", "summary"],
  "policy.approved": ["policies", "tasks", "summary"],
  "policy.effective": ["policies", "tasks", "summary"],
  "service.paused": ["services"],
  "service.resumed": ["services"],
  "staff.invited": ["staff"],
  "booking.created": [
    "metrics",
    "audit",
    "records",
    "summary",
    "supervisor-bookings",
    "load",
    "park-slots",
  ],
  "booking.cancelled": [
    "metrics",
    "audit",
    "records",
    "summary",
    "supervisor-bookings",
    "load",
    "park-slots",
  ],
  "meter.recorded": ["metrics", "summary"],
  "call.refused": ["metrics", "audit", "refusals", "summary"],
  "consent.granted": ["metrics", "audit", "consents", "summary"],
  "consent.denied": ["metrics", "audit", "consents", "summary"],
  "audit.appended": ["metrics", "audit", "verify", "summary"],
};

export function usePortalEvents(enabled: boolean): void {
  const token = useAccessToken();
  const idToken = useIdToken();
  const client = useQueryClient();

  useEffect(() => {
    if (!enabled || !token) return;
    const params = new URLSearchParams({ access_token: token });
    if (idToken) params.set("id_token", idToken);
    const url = `${PORTAL_URL}/events?${params.toString()}`;
    const source = new EventSource(url);
    const listeners: Array<[string, () => void]> = Object.entries(EVENT_INVALIDATIONS).map(
      ([eventName, keys]) => {
        const handler = () => {
          for (const key of keys) {
            void client.invalidateQueries({ queryKey: ["portal", key] });
          }
        };
        source.addEventListener(eventName, handler);
        return [eventName, handler];
      },
    );
    return () => {
      for (const [eventName, handler] of listeners) {
        source.removeEventListener(eventName, handler);
      }
      source.close();
    };
  }, [client, enabled, idToken, token]);
}
