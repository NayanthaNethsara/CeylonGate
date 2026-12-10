import { createContext, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ApiError,
  fetchTrip,
  listTrips,
  type TripStateResponse,
  type TripSummary,
} from "@/lib/api";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";

const ACTIVE_TASK_STATES = new Set(["submitted", "working", "input-required"]);

/** How often to look for news the agents bring back on their own. */
function pollInterval(trip: TripStateResponse | null | undefined): number | false {
  if (!trip) return false;
  if (trip.stage === "booking") return 2_500;
  const waiting =
    trip.tasks.some((task) => ACTIVE_TASK_STATES.has(task.state)) ||
    trip.jobs.some((job) => job.state === "running" || job.state === "waiting");
  if (waiting || trip.stage === "awaiting_consent") return 6_000;
  return trip.bookings.length ? 30_000 : false;
}

interface ConciergeContextValue {
  input: string;
  setInput: (value: string) => void;
  sessionId: string | undefined;
  openTrip: (sessionId: string | undefined) => void;
  trip: TripStateResponse | null;
  acceptTrip: (trip: TripStateResponse) => void;
  pendingMessage: string | null;
  setPendingMessage: (value: string | null) => void;
  unseenUpdates: number;
  markSeen: () => void;
  trips: TripSummary[];
  error: string | null;
  setError: (value: string | null) => void;
  resetTrip: () => void;
  openSignIn: () => void;
}

const ConciergeContext = createContext<ConciergeContextValue | null>(null);

function storageKey(subject: string) {
  return `cinnamon_trip_${subject}`;
}

export function ConciergeProvider({
  children,
  onOpenSignIn,
}: {
  children: ReactNode;
  onOpenSignIn: () => void;
}) {
  const auth = useStoredAuth();
  const queryClient = useQueryClient();
  const token = auth?.accessToken ?? null;
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(() =>
    auth ? (window.localStorage.getItem(storageKey(auth.subject)) ?? undefined) : undefined,
  );
  const [pendingMessage, setPendingMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [seenUpdates, setSeenUpdates] = useState(0);

  const tripQuery = useQuery({
    queryKey: ["trip", sessionId, token],
    queryFn: () => fetchTrip(token, sessionId ?? ""),
    enabled: Boolean(token && sessionId),
    retry: false,
    refetchInterval: (query) => pollInterval(query.state.data),
    refetchIntervalInBackground: true,
  });

  const tripsQuery = useQuery({
    queryKey: ["trips", token],
    queryFn: () => listTrips(token),
    enabled: Boolean(token),
    refetchInterval: 60_000,
  });

  // A trip id from another account, or one the server forgot: start fresh.
  useEffect(() => {
    const failure = tripQuery.error;
    if (!(failure instanceof ApiError)) return;
    if (failure.status === 401) {
      clearStoredAuth();
    } else if (failure.status === 404 || failure.status === 422) {
      setSessionId(undefined);
      if (auth) window.localStorage.removeItem(storageKey(auth.subject));
    }
  }, [tripQuery.error, auth]);

  const trip = tripQuery.data ?? null;
  const updates = trip?.messages.filter((message) => message.kind === "update").length ?? 0;

  // A background agent moved the trip on (booked, approved): the sidebar list follows.
  const tripStage = trip?.stage;
  const tripTitle = trip?.title;
  useEffect(() => {
    if (tripStage) void queryClient.invalidateQueries({ queryKey: ["trips", token] });
  }, [tripStage, tripTitle, token, queryClient]);

  // Updates already there when a trip opens are not news.
  const openedRef = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (trip && openedRef.current !== trip.session_id) {
      openedRef.current = trip.session_id;
      setSeenUpdates(updates);
    }
  }, [trip, updates]);

  function openTrip(next: string | undefined) {
    setSessionId(next);
    setError(null);
    setPendingMessage(null);
    if (!auth) return;
    if (next) window.localStorage.setItem(storageKey(auth.subject), next);
    else window.localStorage.removeItem(storageKey(auth.subject));
  }

  function acceptTrip(next: TripStateResponse) {
    queryClient.setQueryData(["trip", next.session_id, token], next);
    if (next.session_id !== sessionId) {
      openedRef.current = next.session_id;
      openTrip(next.session_id);
    }
    setSeenUpdates(next.messages.filter((message) => message.kind === "update").length);
    void queryClient.invalidateQueries({ queryKey: ["trips", token] });
  }

  return (
    <ConciergeContext.Provider
      value={{
        input,
        setInput,
        sessionId,
        openTrip,
        trip,
        acceptTrip,
        pendingMessage,
        setPendingMessage,
        unseenUpdates: Math.max(0, updates - seenUpdates),
        markSeen: () => setSeenUpdates(updates),
        trips: tripsQuery.data ?? [],
        error,
        setError,
        resetTrip: () => openTrip(undefined),
        openSignIn: onOpenSignIn,
      }}
    >
      {children}
    </ConciergeContext.Provider>
  );
}

export function useConcierge() {
  const ctx = useContext(ConciergeContext);
  if (!ctx) {
    throw new Error("useConcierge must be used within ConciergeProvider");
  }
  return ctx;
}
