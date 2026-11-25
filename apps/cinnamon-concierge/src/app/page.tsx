"use client";

import Link from "next/link";
import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowUp,
  Compass,
  Loader2,
  LogOut,
  RotateCcw,
  Route,
  ShieldAlert,
  ShieldCheck,
  TrainFront,
  Trees,
  type LucideIcon,
} from "lucide-react";
import { ConsentDialog } from "@/components/ConsentDialog";
import { FormattedText } from "@/components/FormattedText";
import { ProtocolTrace } from "@/components/ProtocolTrace";
import {
  ApiError,
  fetchConciergeHealth,
  type ProtocolTraceItem,
  sendConciergeMessage,
} from "@/lib/api";
import {
  clearStoredAuth,
  isWso2Configured,
  REQUESTED_PUBLIC_SCOPES,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

interface ChatMessage {
  role: "guest" | "concierge";
  text: string;
  toolTrace?: ProtocolTraceItem[];
}

const DEMO_PROMPT =
  "Plan my 5-day Ella and Yala trip, check visa GB9948210, check live Yala status, and book trains and safari permit.";
const EXPIRED_ETA_PROMPT =
  "Verify tourist visa ETA for passport DE4410922 and let me know if they are eligible to travel.";

const STARTER_PROMPTS: Array<{
  tag: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
}> = [
  {
    tag: "Signature Journey",
    title: "5-Day Ella & Yala Trip",
    description:
      "Verify visa eligibility, inspect open Yala blocks, and book rail + safari permit.",
    prompt: DEMO_PROMPT,
    icon: Route,
  },
  {
    tag: "Wildlife Safari",
    title: "Live Yala Park Status",
    description: "Query live block closures and route to an open safari zone.",
    prompt:
      "Check live Yala National Park block openings and suggest the best open block right now.",
    icon: Trees,
  },
  {
    tag: "Scenic Rail",
    title: "Kandy to Ella Scenic Trains",
    description: "Search available Sri Lanka Railways schedules and seat classes.",
    prompt: "Search available train schedules from Kandy to Ella for tomorrow morning.",
    icon: TrainFront,
  },
];

export default function Home() {
  const auth = useStoredAuth();
  const [isConsentOpen, setIsConsentOpen] = useState(false);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [conciergeOffline, setConciergeOffline] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchConciergeHealth()
      .then(() => {
        if (!cancelled) {
          setConciergeOffline(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setConciergeOffline(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, isSending]);

  async function handleConfirmConsent() {
    setError(null);
    setIsConsentOpen(false);
    try {
      await startOAuthLogin("/");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to start sign-in");
    }
  }

  function handleResetSession() {
    setMessages([]);
    setSessionId(undefined);
    setError(null);
  }

  async function submitPrompt(promptText: string) {
    const trimmed = promptText.trim();
    if (!trimmed) {
      return;
    }
    if (!auth?.accessToken) {
      setError(null);
      setIsConsentOpen(true);
      return;
    }
    setError(null);
    setIsSending(true);
    setMessages((prev) => [...prev, { role: "guest", text: trimmed }]);

    try {
      const result = await sendConciergeMessage(auth.accessToken, trimmed, sessionId, auth.subject);
      setSessionId(result.session_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "concierge",
          text: result.reply || "Request processed.",
          toolTrace: result.tool_trace,
        },
      ]);
      setInput("");
    } catch (err: unknown) {
      setMessages((prev) =>
        prev.length > 0 && prev[prev.length - 1]?.role === "guest" ? prev.slice(0, -1) : prev,
      );
      if (err instanceof ApiError && err.status === 401) {
        clearStoredAuth();
        setError("Your session expired. Sign in again to continue planning.");
        return;
      }
      setError(err instanceof Error ? err.message : "Concierge request failed");
    } finally {
      setIsSending(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitPrompt(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isSending && input.trim()) {
        void submitPrompt(input);
      }
    }
  }

  const wso2Ready = isWso2Configured();
  const missingScopes = auth
    ? REQUESTED_PUBLIC_SCOPES.filter((scope) => !auth.scopes.includes(scope))
    : [];
  const hasMissingScopes = Boolean(auth) && missingScopes.length > 0;

  return (
    <div className="flex min-h-screen flex-1 flex-col">
      <header className="sticky top-0 z-20 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
              <Compass aria-hidden="true" className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-foreground">
                Cinnamon Life Concierge
              </h1>
              <p className="text-xs text-muted-foreground">Sri Lanka Travel Studio</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {messages.length > 0 && (
              <button
                type="button"
                onClick={handleResetSession}
                className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
              >
                <RotateCcw aria-hidden="true" className="h-3.5 w-3.5" />
                New Trip
              </button>
            )}
            {auth ? (
              <>
                <span
                  title={auth.email ?? auth.displayName}
                  className="inline-flex items-center gap-1.5 rounded-full border border-success/20 bg-success-soft px-3 py-1 text-xs font-medium text-success"
                >
                  <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
                  <span className="max-w-36 truncate">{auth.displayName}</span>
                </span>
                <button
                  type="button"
                  onClick={clearStoredAuth}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                >
                  <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
                  Sign Out
                </button>
              </>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-4 py-1.5 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
              >
                <ShieldCheck aria-hidden="true" className="h-4 w-4" />
                Sign In
              </Link>
            )}
          </div>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-4 px-6 py-5">
        {conciergeOffline && (
          <div
            role="status"
            className="flex items-center gap-2.5 rounded-xl border border-destructive/30 bg-destructive-soft px-4 py-2.5 text-xs text-destructive"
          >
            <AlertCircle aria-hidden="true" className="h-4 w-4 shrink-0" />
            <p>Concierge service is currently unavailable.</p>
          </div>
        )}

        {hasMissingScopes && (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent/30 bg-accent-soft px-4 py-2.5 text-xs text-accent"
          >
            <div className="flex items-center gap-2">
              <ShieldAlert aria-hidden="true" className="h-4 w-4 shrink-0" />
              <span>Additional permissions needed for full itinerary booking.</span>
            </div>
            <button
              type="button"
              onClick={() => setIsConsentOpen(true)}
              className="rounded-lg border border-current/25 bg-surface px-3 py-1 font-medium text-foreground transition-colors hover:bg-surface-elevated"
            >
              Reconnect
            </button>
          </div>
        )}

        <main className="flex h-[calc(100vh-9.5rem)] min-h-[34rem] flex-col overflow-hidden rounded-3xl border border-border bg-surface shadow-xs">
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-6">
            {messages.length === 0 ? (
              <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center py-4 text-center">
                <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
                  <Compass aria-hidden="true" className="h-6 w-6" />
                </span>
                <h2 className="font-display mt-4 text-3xl tracking-tight text-foreground sm:text-4xl">
                  Where in Sri Lanka shall we take you?
                </h2>
                <p className="mt-2 max-w-lg text-sm text-muted-foreground">
                  Plan scenic rail journeys, check Yala safari openings, and confirm travel details
                  in one place.
                </p>

                <div className="mt-7 grid w-full gap-3 text-left sm:grid-cols-3">
                  {STARTER_PROMPTS.map((starter) => {
                    const Icon = starter.icon;
                    return (
                      <button
                        key={starter.title}
                        type="button"
                        onClick={() => setInput(starter.prompt)}
                        className="flex flex-col justify-between gap-3 rounded-2xl border border-border bg-background p-4 text-left transition-colors hover:border-border-strong hover:bg-surface-elevated"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="rounded-full border border-accent/20 bg-accent-soft px-2.5 py-0.5 text-[11px] font-medium text-accent">
                            {starter.tag}
                          </span>
                          <Icon aria-hidden="true" className="h-4 w-4 text-muted-foreground" />
                        </div>
                        <div>
                          <p className="text-sm font-semibold text-foreground">{starter.title}</p>
                          <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                            {starter.description}
                          </p>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="mx-auto max-w-3xl space-y-5">
                {messages.map((item, idx) =>
                  item.role === "guest" ? (
                    <div
                      key={`${item.role}-${idx}`}
                      className="ml-auto max-w-xl rounded-2xl bg-accent px-4 py-3 text-accent-foreground shadow-xs"
                    >
                      <p className="font-mono text-[11px] uppercase tracking-wide opacity-80">
                        {auth?.displayName ?? "Guest"}
                      </p>
                      <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed">
                        {item.text}
                      </p>
                    </div>
                  ) : (
                    <div
                      key={`${item.role}-${idx}`}
                      className="mr-auto flex max-w-2xl items-start gap-3"
                    >
                      <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/20 bg-accent-soft text-accent">
                        <Compass aria-hidden="true" className="h-4 w-4" />
                      </span>
                      <div className="rounded-2xl border border-border bg-surface-elevated px-4 py-3 text-foreground">
                        <p className="mb-1.5 font-mono text-[11px] uppercase tracking-wide text-muted-foreground">
                          Cinnamon Life Concierge
                        </p>
                        <FormattedText text={item.text} />
                        <ProtocolTrace steps={item.toolTrace} />
                      </div>
                    </div>
                  ),
                )}

                {isSending && (
                  <div className="mr-auto flex max-w-md items-center gap-3">
                    <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/20 bg-accent-soft text-accent">
                      <Compass aria-hidden="true" className="h-4 w-4" />
                    </span>
                    <div className="inline-flex items-center gap-2 rounded-2xl border border-border bg-surface-elevated px-4 py-2.5 text-sm text-muted-foreground">
                      <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
                      Planning your itinerary...
                    </div>
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>

          <div className="border-t border-border bg-surface-elevated/40 px-6 py-4">
            <div className="mx-auto max-w-3xl">
              {error && (
                <div
                  role="alert"
                  className="mb-3 flex flex-wrap items-center justify-between gap-2.5 rounded-xl border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-sm text-destructive"
                >
                  <div className="flex items-start gap-2.5">
                    <AlertCircle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
                    <p>{error}</p>
                  </div>
                  {!auth && (
                    <button
                      type="button"
                      onClick={() => setIsConsentOpen(true)}
                      className="rounded-lg border border-destructive/30 bg-surface px-3 py-1 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
                    >
                      Sign In Again
                    </button>
                  )}
                </div>
              )}

              <form
                onSubmit={handleSubmit}
                className="composer-glow rounded-2xl bg-background p-3 transition-colors focus-within:border-accent"
              >
                <textarea
                  rows={1}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask Cinnamon Life Concierge to plan or book your Sri Lanka itinerary... (Enter to send)"
                  className="max-h-36 w-full bg-transparent px-1 py-1 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
                />

                <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2">
                  <div className="flex flex-wrap items-center gap-2">
                    {auth ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-success">
                        <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
                        Ready to book
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setIsConsentOpen(true)}
                        className="text-xs font-medium text-accent underline underline-offset-2"
                      >
                        Sign in to book
                      </button>
                    )}

                    <button
                      type="button"
                      onClick={() => setInput(DEMO_PROMPT)}
                      className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-[11px] font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                    >
                      5-Day Ella & Yala
                    </button>

                    <button
                      type="button"
                      onClick={() => setInput(EXPIRED_ETA_PROMPT)}
                      className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-[11px] font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                    >
                      Check Visa Eligibility
                    </button>
                  </div>

                  {auth ? (
                    <button
                      type="submit"
                      disabled={isSending || !input.trim()}
                      aria-label="Send prompt"
                      className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-accent text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-40"
                    >
                      {isSending ? (
                        <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                      ) : (
                        <ArrowUp aria-hidden="true" className="h-4 w-4" />
                      )}
                    </button>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setIsConsentOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
                    >
                      <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
                      Sign In to Send
                    </button>
                  )}
                </div>
              </form>
            </div>
          </div>
        </main>
      </div>

      <ConsentDialog
        isOpen={isConsentOpen}
        onClose={() => setIsConsentOpen(false)}
        onConfirm={() => void handleConfirmConsent()}
        isWso2Ready={wso2Ready}
      />
    </div>
  );
}
