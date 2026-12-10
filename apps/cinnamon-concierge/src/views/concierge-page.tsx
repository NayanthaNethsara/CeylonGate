import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useMutation } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  BellRingIcon,
  CompassIcon,
  MapIcon,
  PalmtreeIcon,
  PawPrintIcon,
  RotateCcwIcon,
} from "lucide-react";
import { Composer } from "@/components/concierge/composer";
import { JourneyPanel } from "@/components/concierge/journey-panel";
import { MessageList } from "@/components/concierge/message-list";
import { Welcome, type StarterPrompt } from "@/components/concierge/welcome";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import {
  ApiError,
  CEYLONGATE_WEB_URL,
  executeConciergeTrip,
  holdConciergeTrip,
  requestClosureRefund,
  sendConciergeMessage,
  type TripStateResponse,
} from "@/lib/api";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";
import { useConcierge } from "@/lib/concierge-context";

const starterPrompts: StarterPrompt[] = [
  {
    tag: "Start here",
    title: "Plan a trip to Sri Lanka",
    description: "I'll ask a few questions, then plan hotels, trains, safaris and drivers.",
    prompt: "Plan a trip to Sri Lanka",
    icon: CompassIcon,
  },
  {
    tag: "Wildlife",
    title: "Leopards and the hill country",
    description: "The Kandy to Ella train, then Yala safaris, with a driver at every station.",
    prompt: "Plan 6 days for the three of us: scenic trains and Yala safaris, packed pace",
    icon: PawPrintIcon,
  },
  {
    tag: "Slow travel",
    title: "Culture, then the coast",
    description: "Kandy's temples and a relaxed beach finish at Cinnamon Bey.",
    prompt: "A relaxed week for 2 people with culture in Kandy and beach time",
    icon: PalmtreeIcon,
  },
];

const PAGE_TITLE = "Cinnamon Concierge";

export function ConciergePage() {
  const auth = useStoredAuth();
  const token = auth?.accessToken ?? null;
  const {
    input,
    setInput,
    sessionId,
    trip,
    acceptTrip,
    pendingMessage,
    setPendingMessage,
    unseenUpdates,
    markSeen,
    error,
    setError,
    resetTrip,
  } = useConcierge();
  const scrollerRef = useRef<HTMLElement | null>(null);
  // Scroll the conversation itself to its bottom. The composer is docked inside it, so the
  // end of the list would sit under the composer if only the last message were scrolled into view.
  function scrollToEnd(behavior: ScrollBehavior = "smooth") {
    const scroller = scrollerRef.current;
    scroller?.scrollTo({ top: scroller.scrollHeight, behavior });
  }
  const [journeyOpen, setJourneyOpen] = useState(false);

  function onFailure(err: Error) {
    if (err instanceof ApiError && err.status === 401) {
      clearStoredAuth();
      return;
    }
    setError(err.message);
  }

  const chat = useMutation({
    mutationFn: (message: string) => sendConciergeMessage(token, message, sessionId),
    onSuccess: (result: TripStateResponse) => {
      acceptTrip(result);
      setPendingMessage(null);
      setInput("");
    },
    onError: (err: Error, message) => {
      setPendingMessage(null);
      setInput(message);
      onFailure(err);
    },
  });

  const hold = useMutation({
    mutationFn: (id: string) => holdConciergeTrip(token, id),
    onSuccess: acceptTrip,
    onError: onFailure,
  });

  const execute = useMutation({
    mutationFn: (id: string) => executeConciergeTrip(token, id),
    onSuccess: acceptTrip,
    onError: onFailure,
  });

  const refund = useMutation({
    mutationFn: (reference: string) => requestClosureRefund(token, sessionId ?? "", reference),
    onSuccess: acceptTrip,
    onError: onFailure,
  });

  const messages = trip?.messages ?? [];

  // Opening a trip lands on its latest message at once; new messages then glide into view.
  const shownTrip = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (messages.length === 0) return;
    const opened = shownTrip.current !== sessionId;
    shownTrip.current = sessionId;
    scrollToEnd(opened ? "instant" : "smooth");
  }, [sessionId, messages.length, chat.isPending, pendingMessage]);

  // The list scrolls to each new update, so an update is unseen only while the tab is hidden
  // (the guest is approving on CeylonGate, say). Then the tab title carries the count.
  const markSeenRef = useRef(markSeen);
  useEffect(() => {
    markSeenRef.current = markSeen;
  });
  useEffect(() => {
    if (unseenUpdates === 0) {
      document.title = PAGE_TITLE;
    } else if (document.visibilityState === "visible") {
      markSeenRef.current();
    } else {
      document.title = `(${unseenUpdates}) ${PAGE_TITLE}`;
    }
  }, [unseenUpdates]);
  useEffect(() => {
    function onVisible() {
      if (document.visibilityState !== "visible") return;
      scrollToEnd();
      markSeenRef.current();
    }
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      document.removeEventListener("visibilitychange", onVisible);
      document.title = PAGE_TITLE;
    };
  }, []);

  function submitPrompt(promptText: string) {
    const message = promptText.trim();
    if (!message || chat.isPending) return;
    setError(null);
    setPendingMessage(message);
    setInput("");
    markSeen();
    chat.mutate(message);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    submitPrompt(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
      submitPrompt(input);
    }
  }

  const consentHref = trip?.consent
    ? trip.consent.consent_url || `${CEYLONGATE_WEB_URL}/consent/${trip.consent.request_id}`
    : null;

  const hasConversation = messages.length > 0 || Boolean(pendingMessage);
  const hasTrip = Boolean(trip && trip.itinerary.length > 0);

  const errorAlert = error && (
    <Alert variant="destructive">
      <AlertCircleIcon aria-hidden="true" />
      <AlertDescription>{error}</AlertDescription>
    </Alert>
  );

  const composer = (
    <Composer
      value={input}
      onChange={setInput}
      onSubmit={submit}
      onKeyDown={handleKeyDown}
      isPending={chat.isPending}
      signedIn
      onSignIn={() => undefined}
      variant={hasConversation ? "dock" : "hero"}
    />
  );

  const journey = (
    <JourneyPanel
      trip={trip}
      consentHref={consentHref}
      onHold={() => sessionId && hold.mutate(sessionId)}
      isHolding={hold.isPending}
      onCompleteBookings={() => sessionId && execute.mutate(sessionId)}
      isExecuting={execute.isPending}
      onRequestRefund={(reference) => refund.mutate(reference)}
      isRequestingRefund={refund.isPending}
    />
  );

  return (
    <main className="flex min-h-0 flex-1">
      {/* One column the height of the window, like Gemini and Claude: the conversation scrolls
          at the window edge, the trip bar stays at the top and the composer at the bottom. */}
      <section
        ref={scrollerRef}
        aria-label="Conversation"
        className="scroll-thin relative flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto"
      >
        {hasConversation ? (
          <>
            <h1 className="sr-only">Trip planning with the concierge</h1>
            <div className="glass-bar sticky top-0 z-10 flex flex-none items-center justify-between gap-2 px-4 py-2.5 sm:px-6">
              <span className="truncate rounded-full bg-card/80 px-3 py-1 text-sm font-medium text-foreground shadow-sm max-sm:hidden">
                {trip?.title ?? "New Sri Lanka trip"}
              </span>
              <span className="flex items-center gap-2">
                {unseenUpdates > 0 && (
                  <Button
                    type="button"
                    size="sm"
                    onClick={() => {
                      markSeen();
                      scrollToEnd();
                    }}
                    className="animate-rise"
                  >
                    <BellRingIcon aria-hidden="true" />
                    {unseenUpdates} new {unseenUpdates === 1 ? "update" : "updates"}
                  </Button>
                )}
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
              </span>
            </div>

            <div className="flex-1 pt-4">
              <MessageList
                messages={messages}
                pendingMessage={pendingMessage}
                isPending={chat.isPending}
                stage={trip?.stage ?? "gather"}
                suggestions={trip?.suggestions ?? []}
                onSuggestion={submitPrompt}
              />
            </div>

            <div className="composer-dock sticky bottom-0 z-10 shrink-0 px-4 pt-6 pb-4 sm:px-6">
              <div className="mx-auto flex w-full max-w-3xl flex-col gap-2.5">
                {errorAlert}
                {composer}
              </div>
            </div>
          </>
        ) : (
          <div className="min-h-0 flex-1 overflow-hidden">
            <Welcome
              name={auth?.displayName.split(" ")[0] ?? null}
              starters={starterPrompts}
              onPickStarter={submitPrompt}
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
          className="glass-column scroll-thin hidden w-[440px] shrink-0 animate-rise overflow-y-auto p-6 xl:block"
        >
          {journey}
        </aside>
      )}

      <Sheet open={journeyOpen} onOpenChange={setJourneyOpen}>
        <SheetContent
          side="right"
          title="Your journey"
          className="w-[min(28rem,94vw)] overflow-y-auto p-6 pt-12"
        >
          {journey}
        </SheetContent>
      </Sheet>
    </main>
  );
}
