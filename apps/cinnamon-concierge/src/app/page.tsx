"use client";

import { FormEvent, KeyboardEvent, useState } from "react";
import {
  AlertCircle,
  ArrowUp,
  CheckCircle2,
  Compass,
  Globe,
  KeyRound,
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
import { ThemeToggle } from "@/components/ThemeToggle";
import { type ProtocolTraceItem, sendConciergeMessage } from "@/lib/api";
import {
  buildAuthFromToken,
  clearStoredAuth,
  isWso2Configured,
  REQUESTED_PUBLIC_SCOPES,
  saveStoredAuth,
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

const STARTER_PROMPTS: Array<{
  tag: string;
  title: string;
  description: string;
  prompt: string;
  icon: LucideIcon;
}> = [
  {
    tag: "Passport GB9948210",
    title: "5-Day Ella & Yala Trip",
    description: "Verify ETA via A2A, inspect open Yala blocks, and book rail + safari permit.",
    prompt: DEMO_PROMPT,
    icon: Route,
  },
  {
    tag: "Wildlife MCP",
    title: "Live Yala Park Status",
    description: "Query live block closures and route to an open safari zone.",
    prompt:
      "Check live Yala National Park block openings and suggest the best open block right now.",
    icon: Trees,
  },
  {
    tag: "Railways MCP",
    title: "Kandy to Ella Scenic Trains",
    description: "Search available Sri Lanka Railways schedules and seat classes.",
    prompt: "Search available train schedules from Kandy to Ella for tomorrow morning.",
    icon: TrainFront,
  },
];

export default function Home() {
  const auth = useStoredAuth();
  const [isConsentOpen, setIsConsentOpen] = useState(false);
  const [showManualToken, setShowManualToken] = useState(false);
  const [manualToken, setManualToken] = useState("");
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleConfirmConsent() {
    setError(null);
    setIsConsentOpen(false);
    try {
      await startOAuthLogin();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to start WSO2 consent");
    }
  }

  function handleSaveManualToken(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = manualToken.trim();
    if (!trimmed) {
      return;
    }
    const parsed = buildAuthFromToken(trimmed);
    saveStoredAuth(parsed);
    setManualToken("");
    setShowManualToken(false);
    setError(null);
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
    setError(null);
    setIsSending(true);
    setMessages((prev) => [...prev, { role: "guest", text: trimmed }]);

    try {
      const result = await sendConciergeMessage(
        auth?.accessToken ?? null,
        trimmed,
        sessionId,
        auth?.subject ?? "guest-demo",
      );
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
  const grantedMcpCount = auth
    ? REQUESTED_PUBLIC_SCOPES.filter((scope) => auth.scopes.includes(scope)).length
    : 0;
  const hasMissingScopes = Boolean(auth) && grantedMcpCount === 0;

  return (
    <div className="flex min-h-screen flex-1 flex-col">
      <header className="sticky top-0 z-20 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center justify-between gap-4 px-6 py-3.5">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
              <Compass aria-hidden="true" className="h-5 w-5" />
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-base font-semibold tracking-tight text-foreground">
                  Cinnamon Life Concierge
                </h1>
                <span className="rounded-full border border-accent/20 bg-accent-soft px-2.5 py-0.5 font-mono text-[11px] font-medium text-accent">
                  External B2B Partner
                </span>
              </div>
              <p className="text-xs text-muted-foreground">
                Delegated Travel Studio on CeylonGate DPI
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <ThemeToggle />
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
                  className={
                    hasMissingScopes
                      ? "inline-flex items-center gap-1.5 rounded-full border border-destructive/25 bg-destructive-soft px-2.5 py-0.5 font-mono text-xs font-medium text-destructive"
                      : "inline-flex items-center gap-1.5 rounded-full border border-success/20 bg-success-soft px-2.5 py-0.5 font-mono text-xs font-medium text-success"
                  }
                >
                  <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
                  {grantedMcpCount}/{REQUESTED_PUBLIC_SCOPES.length} MCP scopes
                </span>
                <button
                  type="button"
                  onClick={clearStoredAuth}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
                >
                  <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
                  Revoke
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setIsConsentOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-4 py-1.5 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
              >
                <ShieldCheck aria-hidden="true" className="h-4 w-4" />
                Grant Scoped Consent
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowManualToken((prev) => !prev)}
              aria-expanded={showManualToken}
              className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
            >
              <KeyRound aria-hidden="true" className="h-3.5 w-3.5" />
              {showManualToken ? "Hide Token" : "Token"}
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-4 px-6 py-5">
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-border bg-surface px-4 py-2.5 text-xs shadow-2xs">
          <div className="flex flex-wrap items-center gap-3 text-muted-foreground">
            <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
              <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
              Public MCP Gateway
            </span>
            <span aria-hidden="true" className="text-border-strong">
              /
            </span>
            <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
              <Globe aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
              Immigration A2A
            </span>
          </div>
          <span
            className={
              hasMissingScopes
                ? "inline-flex items-center gap-1.5 font-mono font-medium text-destructive"
                : auth
                  ? "inline-flex items-center gap-1.5 font-mono font-medium text-success"
                  : "inline-flex items-center gap-1.5 font-mono font-medium text-muted-foreground"
            }
          >
            <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
            {hasMissingScopes
              ? "Token Missing MCP Scopes"
              : auth
                ? `Consented: ${auth.subject}`
                : "Consent Required"}
          </span>
        </div>

        {hasMissingScopes && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-destructive/30 bg-destructive-soft px-4 py-3 text-xs text-destructive"
          >
            <ShieldAlert aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
            <p>
              Your WSO2 access token has 0 of {REQUESTED_PUBLIC_SCOPES.length} required public MCP
              scopes. In WSO2 Console, set API Authorization Policy to No Policy (or assign RBAC
              roles) on Cinnamon Concierge, then Revoke and re-consent.
            </p>
          </div>
        )}

        {showManualToken && (
          <form
            onSubmit={handleSaveManualToken}
            className="flex flex-wrap items-center gap-2.5 rounded-xl border border-border bg-surface p-3.5 shadow-xs"
          >
            <input
              type="password"
              value={manualToken}
              onChange={(event) => setManualToken(event.target.value)}
              placeholder="Paste a delegated WSO2 JWT token for testing..."
              className="min-w-64 flex-1 rounded-lg border border-border bg-background px-3 py-1.5 font-mono text-xs text-foreground placeholder:text-muted-foreground focus:border-accent focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-lg bg-accent px-3.5 py-1.5 text-xs font-medium text-accent-foreground transition-opacity hover:opacity-90"
            >
              Use Token
            </button>
          </form>
        )}

        <main className="flex h-[calc(100vh-12rem)] min-h-[34rem] flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
          <div className="flex-1 space-y-5 overflow-y-auto px-6 py-6">
            {messages.length === 0 ? (
              <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center py-4 text-center">
                <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
                  <Compass aria-hidden="true" className="h-6 w-6" />
                </span>
                <h2 className="mt-4 text-xl font-semibold tracking-tight text-foreground">
                  Where in Sri Lanka shall we take you?
                </h2>
                <p className="mt-1.5 max-w-lg text-sm text-muted-foreground">
                  Grant scoped consent above, then ask the concierge to verify tourist ETA
                  eligibility, inspect live Yala park blocks, search trains, and book permits.
                </p>

                <div className="mt-6 grid w-full gap-3 text-left sm:grid-cols-3">
                  {STARTER_PROMPTS.map((starter) => {
                    const Icon = starter.icon;
                    return (
                      <button
                        key={starter.title}
                        type="button"
                        onClick={() => setInput(starter.prompt)}
                        className="flex flex-col justify-between gap-3 rounded-xl border border-border bg-background p-4 text-left transition-colors hover:border-border-strong hover:bg-surface-elevated"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="rounded-full border border-accent/20 bg-accent-soft px-2 py-0.5 font-mono text-[11px] font-medium text-accent">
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
                        Guest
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
                      Consulting CeylonGate MCP and Immigration A2A...
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="border-t border-border bg-surface-elevated/40 px-6 py-4">
            <div className="mx-auto max-w-3xl">
              {error && (
                <div
                  role="alert"
                  className="mb-3 flex items-start gap-2.5 rounded-xl border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-sm text-destructive"
                >
                  <AlertCircle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
                  <p>Error: {error}</p>
                </div>
              )}

              <form
                onSubmit={handleSubmit}
                className="rounded-2xl border border-border bg-background p-3 shadow-xs transition-colors focus-within:border-accent"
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
                  <div className="flex flex-wrap items-center gap-2.5">
                    {auth ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-medium text-success">
                        <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
                        Scoped session active
                      </span>
                    ) : (
                      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <span>Consent required before booking</span>
                        <button
                          type="button"
                          onClick={() => setIsConsentOpen(true)}
                          className="font-medium text-accent underline underline-offset-2"
                        >
                          Grant Consent
                        </button>
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={() => setInput(DEMO_PROMPT)}
                      className="rounded-full border border-border bg-surface px-2.5 py-0.5 text-[11px] font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                    >
                      Load 5-Day Demo
                    </button>
                  </div>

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
