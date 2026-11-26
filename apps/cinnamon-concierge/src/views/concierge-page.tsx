import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  ArrowUpIcon,
  CompassIcon,
  Loader2Icon,
  LogOutIcon,
  RotateCcwIcon,
  RouteIcon,
  ShieldAlertIcon,
  ShieldCheckIcon,
  TrainFrontIcon,
  TreesIcon,
  type LucideIcon,
} from "lucide-react";
import { ConsentDialog } from "@/components/consent-dialog";
import { FormattedText } from "@/components/formatted-text";
import { ProtocolTrace } from "@/components/protocol-trace";
import { Alert, AlertAction, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  fetchConciergeHealth,
  sendConciergeMessage,
  type ProtocolTraceItem,
} from "@/lib/api";
import {
  clearStoredAuth,
  isWso2Configured,
  REQUESTED_PUBLIC_SCOPES,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

type ChatMessage = {
  role: "guest" | "concierge";
  text: string;
  toolTrace?: ProtocolTraceItem[];
};

const DEMO_PROMPT =
  "Plan my 5-day Ella and Yala trip, check visa GB9948210, check live Yala status, and book trains and safari permit.";
const EXPIRED_ETA_PROMPT =
  "Verify tourist visa ETA for passport DE4410922 and let me know if they are eligible to travel.";

const starterPrompts: {
  tag: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
}[] = [
  {
    tag: "Signature journey",
    title: "5-day Ella and Yala trip",
    description: "Check visa eligibility, find open Yala blocks, book rail and a safari permit.",
    prompt: DEMO_PROMPT,
    icon: RouteIcon,
  },
  {
    tag: "Wildlife safari",
    title: "Live Yala park status",
    description: "See block closures and get routed to an open safari zone.",
    prompt:
      "Check live Yala National Park block openings and suggest the best open block right now.",
    icon: TreesIcon,
  },
  {
    tag: "Scenic rail",
    title: "Kandy to Ella trains",
    description: "Search Sri Lanka Railways schedules and seats.",
    prompt: "Search available train schedules from Kandy to Ella for tomorrow morning.",
    icon: TrainFrontIcon,
  },
];

export function ConciergePage() {
  const auth = useStoredAuth();
  const [consentOpen, setConsentOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string>();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement | null>(null);

  const health = useQuery({ queryKey: ["health"], queryFn: fetchConciergeHealth, retry: false });
  const chat = useMutation({
    mutationFn: (message: string) =>
      sendConciergeMessage(auth?.accessToken ?? null, message, sessionId, auth?.subject),
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, chat.isPending]);

  const identityServerReady = isWso2Configured();
  const missingScopes = auth
    ? REQUESTED_PUBLIC_SCOPES.filter((scope) => !auth.scopes.includes(scope))
    : [];

  async function continueToSignIn() {
    setConsentOpen(false);
    setError(null);
    try {
      await startOAuthLogin("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start sign-in.");
    }
  }

  function resetTrip() {
    setMessages([]);
    setSessionId(undefined);
    setError(null);
  }

  function submitPrompt(promptText: string) {
    const message = promptText.trim();
    if (!message) {
      return;
    }
    if (!auth?.accessToken) {
      setConsentOpen(true);
      return;
    }
    setError(null);
    setMessages((previous) => [...previous, { role: "guest", text: message }]);
    chat.mutate(message, {
      onSuccess: (result) => {
        setSessionId(result.session_id);
        setMessages((previous) => [
          ...previous,
          {
            role: "concierge",
            text: result.reply || "Request processed.",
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
      if (!chat.isPending) {
        submitPrompt(input);
      }
    }
  }

  return (
    <div className="flex min-h-svh flex-col">
      <header className="sticky top-0 z-20 border-b bg-background/90 backdrop-blur">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-2.5">
            <span className="flex size-9 items-center justify-center bg-primary text-primary-foreground">
              <CompassIcon className="size-5" aria-hidden="true" />
            </span>
            <div>
              <h1 className="text-sm font-semibold">Cinnamon Life Concierge</h1>
              <p className="text-xs text-muted-foreground">Sri Lanka travel studio</p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {messages.length > 0 && (
              <Button variant="outline" size="sm" onClick={resetTrip}>
                <RotateCcwIcon aria-hidden="true" />
                New trip
              </Button>
            )}
            {auth ? (
              <>
                <Badge variant="secondary" title={auth.email ?? auth.displayName}>
                  <span aria-hidden="true" className="size-1.5 bg-success" />
                  <span className="max-w-36 truncate">{auth.displayName}</span>
                </Badge>
                <Button variant="ghost" size="sm" onClick={clearStoredAuth}>
                  <LogOutIcon aria-hidden="true" />
                  Sign out
                </Button>
              </>
            ) : (
              <Button size="sm" onClick={() => setConsentOpen(true)}>
                <ShieldCheckIcon aria-hidden="true" />
                Sign in
              </Button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-4 px-4 py-5 sm:px-6">
        {health.isError && (
          <Alert variant="destructive">
            <AlertCircleIcon aria-hidden="true" />
            <AlertDescription>The concierge service is unavailable right now.</AlertDescription>
          </Alert>
        )}
        {missingScopes.length > 0 && (
          <Alert>
            <ShieldAlertIcon aria-hidden="true" />
            <AlertDescription>
              More permissions are needed to book your full itinerary.
            </AlertDescription>
            <AlertAction>
              <Button variant="outline" size="sm" onClick={() => setConsentOpen(true)}>
                Reconnect
              </Button>
            </AlertAction>
          </Alert>
        )}

        <Card className="min-h-[34rem] flex-1">
          <CardContent className="flex-1 overflow-y-auto">
            {messages.length === 0 ? (
              <div className="mx-auto flex max-w-3xl flex-col items-center gap-6 py-8 text-center">
                <span className="flex size-12 items-center justify-center bg-primary text-primary-foreground">
                  <CompassIcon className="size-6" aria-hidden="true" />
                </span>
                <div className="flex flex-col gap-2">
                  <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                    Where in Sri Lanka shall we take you?
                  </h2>
                  <p className="text-muted-foreground">
                    Plan scenic rail journeys, check Yala safari openings and confirm travel details
                    in one place.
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
                        className="text-left"
                      >
                        <Card size="sm" className="h-full transition-colors hover:bg-muted">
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
                      <p className="text-[10px] tracking-wide uppercase opacity-80">
                        {auth?.displayName ?? "Guest"}
                      </p>
                      <p className="mt-1 text-xs leading-relaxed whitespace-pre-wrap">
                        {message.text}
                      </p>
                    </div>
                  ) : (
                    <div key={index} className="mr-auto flex max-w-2xl items-start gap-3">
                      <span className="flex size-8 shrink-0 items-center justify-center border bg-muted text-primary">
                        <CompassIcon className="size-4" aria-hidden="true" />
                      </span>
                      <div className="border bg-muted/50 px-4 py-3">
                        <p className="mb-1.5 text-[10px] tracking-wide text-muted-foreground uppercase">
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
                    Planning your itinerary…
                  </p>
                )}
                <div ref={endRef} />
              </div>
            )}
          </CardContent>

          <CardFooter className="flex-col items-stretch gap-3 border-t">
            {error && (
              <Alert variant="destructive">
                <AlertCircleIcon aria-hidden="true" />
                <AlertDescription>{error}</AlertDescription>
                {!auth && (
                  <AlertAction>
                    <Button variant="outline" size="sm" onClick={() => setConsentOpen(true)}>
                      Sign in again
                    </Button>
                  </AlertAction>
                )}
              </Alert>
            )}
            <form onSubmit={submit} className="flex flex-col gap-2">
              <Textarea
                aria-label="Message the concierge"
                rows={2}
                value={input}
                onChange={(event) => setInput(event.target.value)}
                onKeyDown={handleKeyDown}
                placeholder="Ask the concierge to plan or book your Sri Lanka trip (Enter to send)"
              />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  {auth ? (
                    <Badge variant="outline" className="text-success">
                      <ShieldCheckIcon aria-hidden="true" />
                      Ready to book
                    </Badge>
                  ) : (
                    <Button
                      variant="link"
                      size="sm"
                      type="button"
                      onClick={() => setConsentOpen(true)}
                    >
                      Sign in to book
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    size="xs"
                    type="button"
                    onClick={() => setInput(DEMO_PROMPT)}
                  >
                    5-day Ella and Yala
                  </Button>
                  <Button
                    variant="outline"
                    size="xs"
                    type="button"
                    onClick={() => setInput(EXPIRED_ETA_PROMPT)}
                  >
                    Check visa eligibility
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
                  <Button type="button" onClick={() => setConsentOpen(true)}>
                    <ShieldCheckIcon aria-hidden="true" />
                    Sign in to send
                  </Button>
                )}
              </div>
            </form>
          </CardFooter>
        </Card>
      </main>

      <footer className="border-t px-4 py-3 text-xs text-muted-foreground sm:px-6">
        Demo partner, outside government. Ministry systems are sandboxed.
      </footer>

      <ConsentDialog
        open={consentOpen}
        onOpenChange={setConsentOpen}
        onConfirm={() => void continueToSignIn()}
        identityServerReady={identityServerReady}
      />
    </div>
  );
}
