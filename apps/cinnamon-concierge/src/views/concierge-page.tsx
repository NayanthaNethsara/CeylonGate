import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  ArrowUpIcon,
  CompassIcon,
  ExternalLinkIcon,
  Loader2Icon,
  LogOutIcon,
  RotateCcwIcon,
  RouteIcon,
  ShieldCheckIcon,
  TrainFrontIcon,
  TreesIcon,
  type LucideIcon,
} from "lucide-react";
import { SignInDialog } from "@/components/sign-in-dialog";
import { FormattedText } from "@/components/formatted-text";
import { ProtocolTrace } from "@/components/protocol-trace";
import { ThemeToggle } from "@/components/theme-toggle";
import { Alert, AlertAction, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import {
  ApiError,
  CEYLONGATE_WEB_URL,
  executeConciergeTrip,
  fetchConciergeHealth,
  fetchSessionStatus,
  sendConciergeMessage,
  type ProtocolTraceItem,
  type TripStateResponse,
} from "@/lib/api";
import {
  clearStoredAuth,
  isWso2Configured,
  signInDemoGuest,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";
import { formatAuthError } from "@/lib/errors";

type ChatMessage = {
  role: "guest" | "concierge";
  text: string;
  toolTrace?: ProtocolTraceItem[];
};

const DEMO_PROMPT =
  "Plan a 5-day trip for Anna, Jonas and Lena Müller: Colombo stay, Kandy-Ella train, Yala safari, and ETAs for all three.";
const YALA_PROMPT =
  "Check live Yala National Park block openings and find an open safari slot for 3 guests.";
const TRAIN_PROMPT = "Search Kandy to Ella first class train seats for 3 guests tomorrow morning.";

const starterPrompts: {
  tag: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
}[] = [
  {
    tag: "Signature journey",
    title: "5-day Ella, Yala & ETA trip",
    description: "Hold rooms, avoid closed Yala blocks, request consent, and submit 3 ETAs.",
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

const SOURCE_LABELS = {
  hotel: "Hotel",
  railways: "Railways",
  wildlife: "Wildlife",
  immigration: "Immigration",
  uber: "Uber",
} as const;

export function ConciergePage() {
  const auth = useStoredAuth();
  const [signInOpen, setSignInOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string>();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [tripState, setTripState] = useState<TripStateResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const health = useQuery({ queryKey: ["health"], queryFn: fetchConciergeHealth, retry: false });

  const chat = useMutation({
    mutationFn: (message: string) =>
      sendConciergeMessage(auth?.accessToken ?? null, message, sessionId),
  });

  const execute = useMutation({
    mutationFn: (activeSessionId: string) =>
      executeConciergeTrip(auth?.accessToken ?? null, activeSessionId),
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
    enabled: Boolean(auth?.accessToken && sessionId && (hasActiveTask || tripState?.consent)),
    refetchInterval: hasActiveTask ? 4_000 : false,
  });

  const currentTrip = liveStatus.data ?? tripState;
  const identityServerReady = isWso2Configured();

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, chat.isPending]);

  async function continueToSignIn() {
    setSignInOpen(false);
    setError(null);
    try {
      await startOAuthLogin("/");
    } catch (err) {
      setError(formatAuthError(err, "Could not start sign-in."));
    }
  }

  async function continueAsDemoGuest() {
    setSignInOpen(false);
    setError(null);
    try {
      await signInDemoGuest();
    } catch (err) {
      setError(formatAuthError(err, "Demo sign-in failed."));
    }
  }

  function resetTrip() {
    setMessages([]);
    setSessionId(undefined);
    setTripState(null);
    setError(null);
  }

  function submitPrompt(promptText: string) {
    const message = promptText.trim();
    if (!message) {
      return;
    }
    if (!auth?.accessToken) {
      setSignInOpen(true);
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

  return (
    <div className="flex min-h-dvh flex-col [@media(min-width:1024px)_and_(min-height:600px)]:h-dvh [@media(min-width:1024px)_and_(min-height:600px)]:overflow-hidden">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground focus:shadow-lg"
      >
        Skip to main content
      </a>
      <div
        aria-hidden="true"
        className="h-[3px] w-full bg-gradient-to-r from-identity via-identity-accent to-primary"
      />
      <header className="sticky top-0 z-20 border-b border-border/60 bg-background/95 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-screen-2xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="flex size-9 items-center justify-center bg-primary text-primary-foreground">
              <CompassIcon className="size-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-[15px] font-semibold tracking-[-0.015em]">
                Cinnamon Life Concierge
              </h1>
              <p className="text-xs text-muted-foreground">Sri Lanka travel studio</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {messages.length > 0 && (
              <Button type="button" variant="outline" size="sm" onClick={resetTrip}>
                <RotateCcwIcon aria-hidden="true" />
                New trip
              </Button>
            )}
            {auth ? (
              <>
                <Badge variant="secondary" title={auth.email ?? auth.displayName}>
                  <span aria-hidden="true" className="size-1.5 rounded-full bg-success" />
                  <span className="max-w-36 truncate">{auth.displayName}</span>
                </Badge>
                <Button type="button" variant="ghost" size="sm" onClick={clearStoredAuth}>
                  <LogOutIcon aria-hidden="true" />
                  Sign out
                </Button>
              </>
            ) : (
              <Button type="button" size="sm" onClick={() => setSignInOpen(true)}>
                <ShieldCheckIcon aria-hidden="true" />
                Sign in
              </Button>
            )}
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto grid min-h-0 w-full max-w-screen-2xl flex-1 gap-4 px-4 py-3 sm:px-6 lg:grid-cols-[minmax(0,1fr)_360px] lg:overflow-hidden"
      >
        <div className="flex min-h-0 min-w-0 flex-col gap-3">
          {health.isError && (
            <Alert variant="destructive">
              <AlertCircleIcon aria-hidden="true" />
              <AlertDescription>
                The hotel agent service is unavailable. Start it with make dev-hotel-agent.
              </AlertDescription>
            </Alert>
          )}

          <Card size="sm" className="min-h-[26rem] flex-1 overflow-hidden lg:min-h-0">
            <CardContent className="min-h-0 flex-1 overflow-y-auto">
              {messages.length === 0 ? (
                <div className="mx-auto flex max-w-3xl flex-col items-center gap-4 py-4 text-center">
                  <span className="flex size-10 items-center justify-center bg-primary text-primary-foreground">
                    <CompassIcon className="size-5" aria-hidden="true" />
                  </span>
                  <div className="flex flex-col gap-1.5">
                    <h2 className="text-[clamp(1.35rem,1rem+1.2vw,1.85rem)] font-semibold tracking-[-0.02em]">
                      Where in Sri Lanka shall we take you?
                    </h2>
                    <p className="text-muted-foreground">
                      Plan your hotel stay, scenic rail journeys, Yala safari permits, and ETA in
                      one governed flow.
                    </p>
                  </div>
                  <div className="grid w-full gap-3 text-left sm:grid-cols-3">
                    {starterPrompts.map((starter) => {
                      const Icon = starter.icon;
                      return (
                        <button
                          key={starter.title}
                          type="button"
                          onClick={() => setInput(starter.prompt)}
                          className="text-left transition-transform hover:-translate-y-0.5"
                        >
                          <Card
                            size="sm"
                            className="h-full transition-all hover:border-primary/40 hover:shadow-md"
                          >
                            <CardHeader>
                              <div className="flex items-center justify-between gap-2">
                                <Badge variant="secondary">{starter.tag}</Badge>
                                <Icon className="size-4 text-muted-foreground" aria-hidden="true" />
                              </div>
                              <CardTitle>{starter.title}</CardTitle>
                              <CardDescription>{starter.description}</CardDescription>
                            </CardHeader>
                          </Card>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="mx-auto flex max-w-3xl flex-col gap-5">
                  {messages.map((message, index) =>
                    message.role === "guest" ? (
                      <div
                        key={index}
                        className="ml-auto max-w-xl bg-primary px-4 py-3 text-primary-foreground"
                      >
                        <p className="text-[10px] font-semibold tracking-wide uppercase opacity-80">
                          {auth?.displayName ?? "Guest"}
                        </p>
                        <p className="mt-1 text-sm leading-relaxed whitespace-pre-wrap">
                          {message.text}
                        </p>
                      </div>
                    ) : (
                      <div key={index} className="mr-auto flex max-w-2xl items-start gap-3">
                        <span className="flex size-8 shrink-0 items-center justify-center border border-border/60 bg-muted text-primary">
                          <CompassIcon className="size-4" aria-hidden="true" />
                        </span>
                        <div className="border border-border/60 bg-muted/45 px-4 py-3">
                          <p className="mb-1.5 text-[10px] font-semibold tracking-wide text-muted-foreground uppercase">
                            Cinnamon Life Concierge
                          </p>
                          <FormattedText text={message.text} />
                          <ProtocolTrace steps={message.toolTrace} />
                        </div>
                      </div>
                    ),
                  )}
                  {chat.isPending && (
                    <p className="flex items-center gap-2 text-muted-foreground">
                      <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
                      Checking live park and rail availability…
                    </p>
                  )}
                  <div ref={endRef} />
                </div>
              )}
            </CardContent>

            <CardFooter className="shrink-0 flex-col items-stretch gap-2.5 border-t border-border/60 bg-card">
              {error && (
                <Alert variant="destructive">
                  <AlertCircleIcon aria-hidden="true" />
                  <AlertDescription>{error}</AlertDescription>
                  {!auth && (
                    <AlertAction>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setSignInOpen(true)}
                      >
                        Sign in again
                      </Button>
                    </AlertAction>
                  )}
                </Alert>
              )}
              <form
                onSubmit={submit}
                className="flex flex-col gap-2 border border-border bg-muted/35 p-2.5"
              >
                <Textarea
                  id="concierge-input"
                  name="message"
                  aria-label="Message the concierge"
                  rows={2}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask the concierge to plan your Sri Lanka trip (Enter to send)"
                  className="border-0 bg-transparent ring-0 hover:bg-transparent focus-visible:border-transparent focus-visible:bg-transparent focus-visible:ring-0"
                />
                <div className="flex flex-wrap items-center justify-between gap-2 px-1">
                  <div className="flex flex-wrap items-center gap-2">
                    {auth ? (
                      <Badge variant="outline" className="text-success">
                        <ShieldCheckIcon aria-hidden="true" />
                        Signed in
                      </Badge>
                    ) : (
                      <Button
                        variant="link"
                        size="sm"
                        type="button"
                        onClick={() => setSignInOpen(true)}
                      >
                        Sign in to plan
                      </Button>
                    )}
                    <Button
                      variant="outline"
                      size="xs"
                      type="button"
                      onClick={() => setInput(DEMO_PROMPT)}
                    >
                      5-day Ella, Yala &amp; ETA
                    </Button>
                  </div>
                  {auth ? (
                    <Button
                      type="submit"
                      size="icon"
                      aria-label="Send"
                      disabled={chat.isPending || !input.trim()}
                    >
                      {chat.isPending ? (
                        <Loader2Icon className="animate-spin" aria-hidden="true" />
                      ) : (
                        <ArrowUpIcon aria-hidden="true" />
                      )}
                    </Button>
                  ) : (
                    <Button type="button" onClick={() => setSignInOpen(true)}>
                      <ShieldCheckIcon aria-hidden="true" />
                      Sign in to send
                    </Button>
                  )}
                </div>
              </form>
            </CardFooter>
          </Card>
        </div>

        <aside className="flex min-h-0 flex-col gap-4 lg:overflow-y-auto [&>*]:shrink-0">
          <Card size="sm">
            <CardHeader>
              <CardTitle className="text-base">Proposed itinerary</CardTitle>
              <CardDescription>Each item shows which service provides it</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {currentTrip && currentTrip.plan.length > 0 ? (
                currentTrip.plan.map((item, index) => (
                  <div
                    key={`${item.source}-${index}`}
                    className="border border-border/60 bg-muted/40 p-3.5"
                  >
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <Badge variant={item.source === "hotel" ? "secondary" : "outline"}>
                        {SOURCE_LABELS[item.source]}
                      </Badge>
                    </div>
                    <p className="text-sm font-medium text-foreground">{item.title}</p>
                    <p className="text-xs text-muted-foreground">{item.detail}</p>
                    {item.adapted_note && (
                      <p className="mt-1.5 text-xs text-destructive">{item.adapted_note}</p>
                    )}
                  </div>
                ))
              ) : (
                <p className="text-xs text-muted-foreground">
                  Ask the concierge to build an itinerary to see live hotel, rail, wildlife, and ETA
                  steps here.
                </p>
              )}
            </CardContent>
          </Card>

          {currentTrip?.consent && (
            <Card size="sm">
              <CardHeader>
                <CardTitle className="text-base">Government consent</CardTitle>
                <CardDescription>
                  Status: {currentTrip.consent.status}
                  {currentTrip.consent.consent_id ? ` · ${currentTrip.consent.consent_id}` : ""}
                </CardDescription>
              </CardHeader>
              <CardFooter className="flex-col items-stretch gap-2">
                {consentHref && currentTrip.consent.status === "pending" && (
                  <a
                    href={consentHref}
                    target="_blank"
                    rel="noreferrer"
                    className={buttonVariants({ variant: "outline" })}
                  >
                    Review on CeylonGate
                    <ExternalLinkIcon aria-hidden="true" />
                  </a>
                )}
                {currentTrip.bookings.length === 0 && (
                  <Button
                    type="button"
                    className="h-auto min-h-9 py-2 text-center whitespace-normal"
                    disabled={execute.isPending}
                    onClick={completeBookings}
                  >
                    {execute.isPending ? "Booking…" : "Consent approved — complete bookings"}
                  </Button>
                )}
              </CardFooter>
            </Card>
          )}

          {currentTrip && (currentTrip.bookings.length > 0 || currentTrip.tasks.length > 0) && (
            <Card size="sm">
              <CardHeader>
                <CardTitle className="text-base">Confirmed bookings & ETA status</CardTitle>
                <CardDescription>Live from CeylonGate gateway & Sovereign Agent</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                {currentTrip.bookings.map((booking) => (
                  <div
                    key={booking.reference}
                    className="border border-border/60 bg-muted/40 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-foreground">
                        {booking.reference}
                      </span>
                      <Badge variant="secondary">{SOURCE_LABELS[booking.source]}</Badge>
                    </div>
                    <p className="mt-1 text-muted-foreground">{booking.summary}</p>
                  </div>
                ))}
                {currentTrip.tasks.map((task) => (
                  <div
                    key={task.task_id}
                    className="border border-border/60 bg-muted/40 p-3 text-xs"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono font-semibold text-foreground">
                        {task.task_id}
                      </span>
                      <Badge variant={task.state === "completed" ? "secondary" : "outline"}>
                        {task.state}
                      </Badge>
                    </div>
                    {task.status_message && (
                      <p className="mt-1 text-muted-foreground">{task.status_message}</p>
                    )}
                    {task.travellers.length > 0 && (
                      <ul className="mt-2 flex flex-col gap-1 border-t border-border/60 pt-2">
                        {task.travellers.map((traveller) => (
                          <li
                            key={traveller.traveller}
                            className="flex items-center justify-between gap-2"
                          >
                            <span>{traveller.traveller}</span>
                            <span className="font-medium text-foreground">
                              {traveller.status}
                              {traveller.eta_no ? ` · ${traveller.eta_no}` : ""}
                              {traveller.verified ? " (verified)" : ""}
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </CardContent>
            </Card>
          )}
        </aside>
      </main>

      <footer className="border-t border-border/35 px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom,0px))] text-xs text-muted-foreground sm:px-6">
        Demo partner, outside government. Ministry systems are sandboxed.
      </footer>

      <SignInDialog
        open={signInOpen}
        onOpenChange={setSignInOpen}
        onConfirm={() => void continueToSignIn()}
        onDemoSignIn={() => void continueAsDemoGuest()}
        identityServerReady={identityServerReady}
      />
    </div>
  );
}
