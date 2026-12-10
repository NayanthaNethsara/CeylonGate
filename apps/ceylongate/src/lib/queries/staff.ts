import { useMutation, useQueryClient } from "@tanstack/react-query";
import { portal } from "@/lib/api/client";
import type {
  AssistedReceipt,
  AssistedSessionView,
  CaseDetail,
  CaseSummary,
  ChangeEffect,
  FieldConversation,
  HomeSummary,
  LoadForecast,
  Me,
  ParkBlock,
  ParkSlot,
  ParsedChange,
  RailBookingRow,
  RailwaysSummary,
  StaffNotification,
  StateChangeRecord,
  Suggestion,
  SupervisorTrain,
  TaskItem,
  TrainCreateIn,
  TrainStatus,
  TrainUpdateIn,
} from "@/lib/api/staff";
import type {
  CitizenReply,
  CitizenVoiceAudio,
  CitizenVoiceTranscript,
  ConfirmedBooking,
} from "@/lib/api/citizen";
import { useAccessToken, useAction, useApi, useIdToken } from "./core";

export const useMe = () => useApi<Me>(["me"], "/me", "portal", "reference");
export const useStaffNotifications = (enabled = true) =>
  useApi<StaffNotification[]>(
    ["staff-notifications"],
    enabled ? "/me/notifications" : null,
    "portal",
    "live",
  );
export const useMarkStaffNotificationsRead = () =>
  useAction<void>(() => ({ path: "/me/notifications/read" }), ["staff-notifications"]);
export const useTasks = () => useApi<TaskItem[]>(["tasks"], "/tasks", "portal", "live");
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
export const useHomeSummary = () =>
  useApi<HomeSummary>(["summary"], "/home/summary", "portal", "live");
export const useParkStatus = (enabled = true) =>
  useApi<ParkBlock[]>(["park"], enabled ? "/command-box/park-status" : null, "portal", "live");
/** Who a closure, cancellation or delay would reach, shown before the officer confirms it. */
export const useChangeEffect = (target: string | null, from: string, to: string) =>
  useApi<ChangeEffect>(
    ["change-effect", target ?? "", from, to],
    target && from
      ? `/command-box/effect?target=${encodeURIComponent(target)}` +
          `&date_from=${encodeURIComponent(from)}&date_to=${encodeURIComponent(to || from)}`
      : null,
  );
export const useParkSlots = (date: string, enabled = true) =>
  useApi<ParkSlot[]>(
    ["park-slots", date],
    enabled ? `/command-box/park-slots?date=${encodeURIComponent(date)}` : null,
  );
export const useTrainStatus = (enabled = true) =>
  useApi<TrainStatus[]>(
    ["train-status"],
    enabled ? "/command-box/train-status" : null,
    "portal",
    "live",
  );
export const useCommandHistory = () =>
  useApi<StateChangeRecord[]>(["command-history"], "/command-box/history");

/** Send a message to the field update assistant; it returns the new draft. */
export const useInterpret = () =>
  useAction<{ text: string; conversation_id?: string | null }, StateChangeRecord>(
    (body) => ({ path: "/command-box/interpret", body }),
    ["field-conversations", "field-conversation"],
  );
export const useFieldConversations = () =>
  useApi<FieldConversation[]>(["field-conversations"], "/command-box/conversations");
export const useFieldConversation = (conversationId: string | null) =>
  useApi<StateChangeRecord[]>(
    ["field-conversation", conversationId ?? ""],
    conversationId ? `/command-box/conversations/${conversationId}` : null,
  );
export const useConfirmChange = () =>
  useAction<{ id: string; changes?: ParsedChange[] }, StateChangeRecord>(
    ({ id, changes }) => ({
      path: `/command-box/${id}/confirm`,
      body: changes ? { changes } : {},
    }),
    [
      "park",
      "park-slots",
      "train-status",
      "load",
      "command-history",
      "tasks",
      "summary",
      "field-conversations",
      "field-conversation",
    ],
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
    ["field-conversations", "field-conversation"],
  );

export const useCases = (state: string | null = "awaiting_officer") =>
  useApi<CaseSummary[]>(
    ["cases", state],
    `/workbench/cases${state ? `?state=${state}` : "?state="}`,
    "portal",
    "live",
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
  useApi<{ refund_id: string; permit_no: string; reason: string; block_id: string | null }[]>(
    ["refunds"],
    enabled ? "/workbench/refunds" : null,
  );
export const useApproveRefunds = () =>
  useAction<{ refund_ids: string[] }>(
    (body) => ({ path: "/workbench/refunds/approve", body }),
    ["refunds", "tasks"],
  );
/** Reject refunds with a reason; the permit holder is told the reason. */
export const useRejectRefunds = () =>
  useAction<{ refund_ids: string[]; note: string }>(
    (body) => ({ path: "/workbench/refunds/reject", body }),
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

export const useAssistedSession = (sessionId: string | null) =>
  useApi<AssistedSessionView>(
    ["assisted-session", sessionId ?? ""],
    sessionId ? `/staff/assist/sessions/${sessionId}` : null,
  );
/** The officer's open counter session, so a reload picks it up again. */
export const useCurrentAssistedSession = () =>
  useApi<AssistedSessionView | null>(
    ["assisted-session", "current"],
    "/staff/assist/sessions/current",
  );
export const useStartAssistedSession = () =>
  useAction<
    { nic: string; verification_method: "sms_otp" | "nic_in_person"; in_person_reason?: string },
    AssistedSessionView
  >((body) => ({ path: "/staff/assist/sessions", body }), ["assisted-session"]);
export const useVerifyAssistedSession = () =>
  useAction<{ sessionId: string; code: string }, AssistedSessionView>(
    ({ sessionId, code }) => ({
      path: `/staff/assist/sessions/${sessionId}/verify`,
      body: { code },
    }),
    ["assisted-session"],
  );
export const useAssistedTurn = () =>
  useAction<{ sessionId: string; message: string; language: "si" | "ta" | "en" }, CitizenReply>(
    ({ sessionId, message, language }) => ({
      path: `/staff/assist/sessions/${sessionId}/turn`,
      body: { message, language },
    }),
    ["assisted-session"],
  );
export const useAssistedConfirm = () =>
  useAction<
    { sessionId: string; bookingId: string },
    { result: ConfirmedBooking; receipt: AssistedReceipt }
  >(
    ({ sessionId, bookingId }) => ({
      path: `/staff/assist/sessions/${sessionId}/pending/${bookingId}/confirm`,
    }),
    ["assisted-session"],
  );
export const useAssistedCancel = () =>
  useAction<{ sessionId: string; bookingId: string }>(
    ({ sessionId, bookingId }) => ({
      path: `/staff/assist/sessions/${sessionId}/pending/${bookingId}/cancel`,
    }),
    ["assisted-session"],
  );
export const useEndAssistedSession = () =>
  useAction<{ sessionId: string }, AssistedSessionView>(
    ({ sessionId }) => ({ path: `/staff/assist/sessions/${sessionId}/end` }),
    ["assisted-session"],
  );
export const useAssistTranscribeVoice = () =>
  useAction<
    { audio_base64: string; mime_type: string; language: "si" | "ta" | "en" },
    CitizenVoiceTranscript
  >((body) => ({ path: "/staff/assist/voice/transcribe", body }), []);
export const useAssistSpeakVoice = () =>
  useAction<{ text: string; language: "si" | "ta" | "en" }, CitizenVoiceAudio>(
    (body) => ({ path: "/staff/assist/voice/speak", body }),
    [],
  );
