import type { Booking, ConsentLogRow } from "@/lib/api/admin";
import type {
  CitizenAlert,
  CitizenGroupSafariRequest,
  CitizenManualBookResult,
  CitizenNotification,
  CitizenPark,
  CitizenProfile,
  CitizenReply,
  CitizenRequest,
  CitizenSafariSlot,
  CitizenSessionSummary,
  CitizenSessionView,
  CitizenTrainRun,
  CitizenVoiceAudio,
  CitizenVoiceTranscript,
  ConfirmedBooking,
  DataLogActorFilter,
  DataLogPage,
} from "@/lib/api/citizen";
import type { ParkBlock } from "@/lib/api/staff";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ApiError, PORTAL_URL } from "@/lib/api/client";
import { extractApiError, formatHttpFallback } from "@/lib/errors";
import { useAccessToken, useAction, useApi, useApiPages, useIdToken } from "./core";

export const useCitizenTurn = () =>
  useAction<{ message: string; language: string; session_id?: string }, CitizenReply>(
    (body) => ({ path: "/citizen/turn", body }),
    ["citizen-bookings", "citizen-notifications", "citizen-sessions", "citizen-requests"],
  );
export const useTranscribeCitizenVoice = () =>
  useAction<
    { audio_base64: string; mime_type: string; language: "si" | "ta" | "en" },
    CitizenVoiceTranscript
  >((body) => ({ path: "/citizen/voice/transcribe", body }), []);
export const useSpeakCitizenVoice = () =>
  useAction<{ text: string; language: "si" | "ta" | "en" }, CitizenVoiceAudio>(
    (body) => ({ path: "/citizen/voice/speak", body }),
    [],
  );
export const useCitizenSessions = () =>
  useApi<CitizenSessionSummary[]>(["citizen-sessions"], "/citizen/sessions");
export const useCitizenSession = (sessionId?: string) =>
  useApi<CitizenSessionView>(
    ["citizen-session", sessionId ?? ""],
    sessionId ? `/citizen/sessions/${sessionId}` : null,
  );
/**
 * Writes a chat session straight into the cache entry `useCitizenSession` reads,
 * so a reply shows without waiting for a refetch. Keys must match `useApi`.
 */
export function useCitizenSessionCache() {
  const client = useQueryClient();
  const token = useAccessToken();
  const idToken = useIdToken();
  return {
    update: (
      sessionId: string,
      updater: (previous: CitizenSessionView | undefined) => CitizenSessionView | undefined,
    ) =>
      client.setQueryData<CitizenSessionView>(
        ["portal", "citizen-session", sessionId, token, idToken],
        updater,
      ),
    refresh: (sessionId: string) =>
      client.invalidateQueries({ queryKey: ["portal", "citizen-session", sessionId] }),
  };
}
export const useDeleteCitizenSession = () =>
  useAction<{ sessionId: string }>(
    ({ sessionId }) => ({ path: `/citizen/sessions/${sessionId}`, method: "DELETE" }),
    ["citizen-sessions"],
  );
export const useCitizenNotifications = () =>
  useApi<CitizenNotification[]>(
    ["citizen-notifications"],
    "/citizen/notifications",
    "portal",
    "live",
  );
export const useConfirmPending = () =>
  useAction<{ sessionId: string; bookingId: string }, ConfirmedBooking>(
    ({ sessionId, bookingId }) => ({
      path: `/citizen/sessions/${sessionId}/pending/${bookingId}/confirm`,
    }),
    [
      "citizen-bookings",
      "data-log",
      "citizen-notifications",
      "citizen-session",
      "citizen-requests",
    ],
  );
export const useCancelPending = () =>
  useAction<{ sessionId: string; bookingId: string }>(
    ({ sessionId, bookingId }) => ({
      path: `/citizen/sessions/${sessionId}/pending/${bookingId}/cancel`,
    }),
    [],
  );
export const useCitizenProfile = () =>
  useApi<CitizenProfile>(["citizen-profile"], "/citizen/me", "portal", "reference");
export const useUpdateCitizenPreferences = () =>
  useAction<{ preferred_language: "si" | "ta" | "en" }, CitizenProfile>(
    (body) => ({ path: "/citizen/me", method: "PATCH", body }),
    ["citizen-profile"],
  );
export const useAddCitizenCompanion = () =>
  useAction<{ nic_no: string; name?: string; relation?: string }, CitizenProfile>(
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
export const useCitizenParks = () =>
  useApi<CitizenPark[]>(["citizen-parks"], "/citizen/parks", "portal", "reference");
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
  useApi<ParkBlock[]>(
    ["citizen-park-blocks", park],
    `/citizen/parks/${park}/status`,
    "portal",
    "live",
  );
export const useCitizenGroupRequests = () =>
  useApi<CitizenGroupSafariRequest[]>(
    ["citizen-group-requests"],
    "/citizen/wildlife/group-requests",
    "portal",
    "live",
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
export const useCitizenAlerts = () =>
  useApi<CitizenAlert[]>(["citizen-alerts"], "/citizen/alerts", "portal", "live");
export const useAcknowledgeCitizenAlert = () =>
  useAction<{ alertId: string }, CitizenAlert>(
    ({ alertId }) => ({ path: `/citizen/alerts/${alertId}/ack` }),
    ["citizen-alerts"],
  );
export const useCitizenParkStatus = () =>
  useApi<ParkBlock[]>(["citizen-park"], "/citizen/park-status", "portal", "live");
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
    ["citizen-bookings", "data-log", "citizen-requests"],
  );
export const useCitizenRequests = () =>
  useApi<CitizenRequest[]>(["citizen-requests"], "/citizen/requests", "portal", "live");
export const useMarkCitizenRequestsSeen = () =>
  useAction<void>(() => ({ path: "/citizen/requests/read" }), ["citizen-requests"]);
export const useForgetCitizenAssistant = () =>
  useAction<void>(
    () => ({ path: "/citizen/memory", method: "DELETE" }),
    ["citizen-sessions", "citizen-session", "citizen-requests"],
  );
export function useDownloadCitizenExport() {
  const token = useAccessToken();
  const idToken = useIdToken();
  return useMutation({
    mutationFn: async () => {
      const headers: Record<string, string> = {};
      if (token) headers.Authorization = `Bearer ${token}`;
      if (idToken) headers["X-CG-Id-Token"] = idToken;
      let response: Response;
      try {
        response = await fetch(`${PORTAL_URL}/citizen/export`, { headers });
      } catch {
        throw new ApiError(0, "UNREACHABLE", formatHttpFallback(0));
      }
      const text = await response.text();
      if (!response.ok) {
        let payload: unknown = null;
        try {
          payload = text ? JSON.parse(text) : null;
        } catch {
          payload = null;
        }
        const resolved = extractApiError(payload, text, response.status);
        throw new ApiError(response.status, resolved.code, resolved.message);
      }
      const blob = new Blob([text], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const day = new Date().toISOString().slice(0, 10);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `ceylongate-my-data-${day}.json`;
      document.body.append(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    },
  });
}
export const useDataLog = (actor: DataLogActorFilter = "all") =>
  useApiPages<DataLogPage>(
    ["data-log", actor],
    (before) => `/citizen/data-log?actor=${actor}${before !== null ? `&before=${before}` : ""}`,
    (page) => page.next_before,
  );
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
