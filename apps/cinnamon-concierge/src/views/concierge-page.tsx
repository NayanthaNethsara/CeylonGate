import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  MapIcon,
  RotateCcwIcon,
  RouteIcon,
  TrainFrontIcon,
  TreesIcon,
} from "lucide-react";
import { Composer } from "@/components/concierge/composer";
import { JourneyPanel } from "@/components/concierge/journey-panel";
import { MessageList } from "@/components/concierge/message-list";
import { Welcome, type StarterPrompt } from "@/components/concierge/welcome";
import { Alert, AlertAction, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import {
  ApiError,
  CEYLONGATE_WEB_URL,
  executeConciergeTrip,
  fetchSessionStatus,
  requestClosureRefund,
  sendConciergeMessage,
} from "@/lib/api";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";
import { useConcierge } from "@/lib/concierge-context";

const DEMO_PROMPT =
  "Plan a 5-day trip for Anna, Jonas and Lena Müller: Colombo stay, Kandy-Ella train, Yala safari, and ETAs for all three.";
const YALA_PROMPT =
  "Check live Yala National Park block openings and find an open safari slot for 3 guests.";
const TRAIN_PROMPT = "Search Kandy to Ella first class train seats for 3 guests tomorrow morning.";

const starterPrompts: StarterPrompt[] = [
  {
    tag: "Signature journey",
    title: "5-day Ella, Yala & ETA trip",
    description:
      "Hold rooms, avoid closed Yala blocks, request consent, schedule fleet pickup, and submit 3 ETAs.",
    prompt: DEMO_PROMPT,
    icon: RouteIcon,
  },
  {
    tag: "Wildlife safari",
    title: "Live Yala park status",
    description: "Read block closures and route around closed zones automatically.",
    prompt: YALA_PROMPT,
    icon: TreesIcon,
  },
  {
    tag: "Scenic rail",
    title: "Kandy to Ella trains",
    description: "Search Sri Lanka Railways partner-allocated seats.",
    prompt: TRAIN_PROMPT,
    icon: TrainFrontIcon,
  },
];

export function ConciergePage() {
  const auth = useStoredAuth();
  const {
    input,
    setInput,
    sessionId,
    setSessionId,
    messages,
    setMessages,
    tripState,
    setTripState,
    error,
    setError,
    resetTrip,
    openSignIn,
  } = useConcierge();
  const endRef = useRef<HTMLDivElement | null>(null);
  const [journeyOpen, setJourneyOpen] = useState(false);

  const chat = useMutation({
    mutationFn: (message: string) =>
      sendConciergeMessage(auth?.accessToken ?? null, message, sessionId),
  });

  const execute = useMutation({
    mutationFn: (activeSessionId: string) =>
      executeConciergeTrip(auth?.accessToken ?? null, activeSessionId),
  });

  const refund = useMutation({
    mutationFn: (reference: string) =>
      requestClosureRefund(auth?.accessToken ?? null, sessionId ?? "", reference),
    onSuccess: (data) => setTripState(data),
  });

  const hasActiveTask = Boolean(
    tripState?.tasks.some(
      (task) =>
        task.state === "working" || task.state === "input-required" || task.state === "submitted",
    ),
  );

  const liveStatus = useQuery({
    queryKey: ["session-status", sessionId, auth?.accessToken],
    queryFn: () => fetchSessionStatus(auth?.accessToken ?? null, sessionId ?? ""),
    // Bookings can still change after they are made (a park closure, a refund decision), so a
    // trip with bookings keeps checking, more slowly.
    enabled: Boolean(
      auth?.accessToken &&
      sessionId &&
      (hasActiveTask || tripState?.consent || tripState?.bookings.length),
    ),
    refetchInterval: hasActiveTask ? 4_000 : tripState?.bookings.length ? 15_000 : false,
  });

  const currentTrip = liveStatus.data ?? tripState;

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, chat.isPending]);

  function submitPrompt(promptText: string) {
    const message = promptText.trim();
    if (!message) {
      return;
    }
    if (!auth?.accessToken) {
      openSignIn();
      return;
    }
    setError(null);
    setMessages((previous) => [...previous, { role: "guest", text: message }]);
    chat.mutate(message, {
      onSuccess: (result) => {
        setSessionId(result.session_id);
        setTripState(result);
        setMessages((previous) => [
          ...previous,
          {
            role: "concierge",
            text: result.reply || "Itinerary prepared.",
            toolTrace: result.tool_trace,
          },
        ]);
        setInput("");
      },
      onError: (err) => {
        setMessages((previous) => previous.slice(0, -1));
        if (err instanceof ApiError && err.status === 401) {
          clearStoredAuth();
          setError("Your session expired. Sign in again to keep planning.");
          return;
        }
        setError(err.message);
      },
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    submitPrompt(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) {
        return;
      }
      if (!chat.isPending) {
        submitPrompt(input);
      }
    }
  }

  function completeBookings() {
    if (!sessionId) return;
    setError(null);
    execute.mutate(sessionId, {
      onSuccess: (result) => {
        setTripState(result);
        setMessages((previous) => [
          ...previous,
          {
            role: "concierge",
            text: result.reply,
            toolTrace: result.tool_trace,
          },
        ]);
      },
      onError: (err) => setError(err.message),
    });
  }

  const consentHref = currentTrip?.consent
    ? currentTrip.consent.consent_url ||
      `${CEYLONGATE_WEB_URL}/consent/${currentTrip.consent.request_id}`
    : null;

  const hasConversation = messages.length > 0;
  const hasTrip = Boolean(
    currentTrip &&
    (currentTrip.plan.length > 0 ||
      currentTrip.consent ||
      currentTrip.bookings.length > 0 ||
      currentTrip.tasks.length > 0),
  );

  const errorAlert = error && (
    <Alert variant="destructive">
      <AlertCircleIcon aria-hidden="true" />
      <AlertDescription>{error}</AlertDescription>
      {!auth && (
        <AlertAction>
          <Button type="button" variant="outline" size="sm" onClick={openSignIn}>
            Sign in again
          </Button>
        </AlertAction>
      )}
    </Alert>
  );

  const composer = (
    <Composer
      value={input}
      onChange={setInput}
      onSubmit={submit}
      onKeyDown={handleKeyDown}
      isPending={chat.isPending}
      signedIn={Boolean(auth)}
      onSignIn={openSignIn}
      variant={hasConversation ? "dock" : "hero"}
    />
  );

  const journey = (
    <JourneyPanel
      trip={currentTrip}
      consentHref={consentHref}
      onCompleteBookings={completeBookings}
      isExecuting={execute.isPending}
      onRequestRefund={(reference) => refund.mutate(reference)}
      isRequestingRefund={refund.isPending}
    />
  );

  return (
    <main className="flex min-h-0 flex-1">
      <section aria-label="Conversation" className="relative flex min-h-0 min-w-0 flex-1 flex-col">
        {hasConversation ? (
          <>
            <h1 className="sr-only">Trip planning with the concierge</h1>
            <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex items-center justify-end gap-2 px-4 pt-3 sm:px-6 [&>*]:pointer-events-auto">
              {hasTrip && (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setJourneyOpen(true)}
                  className="bg-card xl:hidden"
                >
                  <MapIcon aria-hidden="true" />
                  Your journey
                </Button>
              )}
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={resetTrip}
                className="bg-card lg:hidden"
              >
                <RotateCcwIcon aria-hidden="true" />
                New trip
              </Button>
            </div>

            <div className="scroll-thin min-h-0 flex-1 overflow-y-auto pt-10">
              <MessageList messages={messages} isPending={chat.isPending} endRef={endRef} />
            </div>

            <div className="relative shrink-0 px-4 pb-4 sm:px-6">
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 -top-10 h-10 bg-gradient-to-t from-background to-transparent"
              />
              <div className="mx-auto flex w-full max-w-3xl flex-col gap-2.5">
                {errorAlert}
                {composer}
              </div>
            </div>
          </>
        ) : (
          <div className="scroll-thin min-h-0 flex-1 overflow-y-auto">
            <Welcome
              starters={starterPrompts}
              onPickStarter={setInput}
              composer={
                <div className="flex flex-col gap-3">
                  {errorAlert}
                  {composer}
                </div>
              }
            />
          </div>
        )}
      </section>

      {hasTrip && (
        <aside
          aria-label="Your journey"
          className="scroll-thin hidden w-[420px] shrink-0 animate-rise overflow-y-auto p-3 pl-0 xl:block"
        >
          <div className="hotel-card min-h-full rounded-[1.5rem] p-6">{journey}</div>
        </aside>
      )}

      <Sheet open={journeyOpen} onOpenChange={setJourneyOpen}>
        <SheetContent
          side="right"
          title="Your journey"
          className="w-[min(26rem,92vw)] overflow-y-auto p-6 pt-12"
        >
          {journey}
        </SheetContent>
      </Sheet>
    </main>
  );
}
