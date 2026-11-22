"use client";

import { FormEvent, useState } from "react";
import { ConsentDialog } from "@/components/ConsentDialog";
import { sendConciergeMessage } from "@/lib/api";
import {
  buildAuthFromToken,
  clearStoredAuth,
  isWso2Configured,
  saveStoredAuth,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

interface ChatMessage {
  role: "guest" | "concierge";
  text: string;
}

const DEMO_PROMPT =
  "Plan my 5-day Ella and Yala trip, check visa GB9948210, check live Yala status, and book trains and safari permit.";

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
        { role: "concierge", text: result.reply || "Request processed." },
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

  const wso2Ready = isWso2Configured();

  return (
    <div className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-6 p-6">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-muted-foreground">
            External B2B Partner
          </p>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Cinnamon Life Concierge
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {auth ? (
            <>
              <span className="rounded border border-border bg-surface px-2.5 py-1 font-mono text-xs text-success">
                Consented: {auth.subject}
              </span>
              <button
                type="button"
                onClick={clearStoredAuth}
                className="rounded border border-border px-3 py-1.5 text-sm font-medium text-foreground"
              >
                Revoke Session
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setIsConsentOpen(true)}
              className="rounded-md bg-accent px-4 py-1.5 text-sm font-medium text-accent-foreground"
            >
              Grant Scoped Consent
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowManualToken((prev) => !prev)}
            className="rounded border border-border px-3 py-1.5 text-xs font-medium text-muted-foreground"
          >
            {showManualToken ? "Hide Token Input" : "Paste Bearer Token"}
          </button>
        </div>
      </header>

      {showManualToken && (
        <form
          onSubmit={handleSaveManualToken}
          className="flex flex-wrap gap-2 rounded-lg border border-border bg-surface p-4"
        >
          <input
            type="password"
            value={manualToken}
            onChange={(event) => setManualToken(event.target.value)}
            placeholder="Paste a delegated WSO2 JWT token for testing..."
            className="min-w-64 flex-1 rounded border border-border bg-background px-3 py-1.5 font-mono text-xs text-foreground"
          />
          <button
            type="submit"
            className="rounded bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground"
          >
            Use Token
          </button>
        </form>
      )}

      <main className="flex flex-1 flex-col gap-4 rounded-lg border border-border bg-surface p-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-muted-foreground">
            Connected to CeylonGate public MCP and Sovereign Immigration A2A agent.
          </p>
          <button
            type="button"
            onClick={() => setInput(DEMO_PROMPT)}
            className="rounded border border-border bg-background px-3 py-1 text-xs font-medium text-foreground"
          >
            Load 5-Day Ella & Yala Prompt
          </button>
        </div>

        <div className="min-h-72 flex-1 space-y-3 overflow-y-auto rounded-md border border-border bg-background p-4">
          {messages.length === 0 && (
            <p className="text-sm text-muted-foreground">
              Start by granting scoped consent (or paste a token), then ask the concierge to check
              your ETA, live Yala block availability, Kandy–Ella trains, and issue permits.
            </p>
          )}
          {messages.map((item, idx) => (
            <div
              key={`${item.role}-${idx}`}
              className={
                item.role === "guest"
                  ? "ml-auto max-w-xl rounded-md border border-border bg-surface p-3"
                  : "mr-auto max-w-xl rounded-md border border-border bg-background p-3"
              }
            >
              <p className="font-mono text-xs uppercase text-muted-foreground">
                {item.role === "guest" ? "Guest" : "Cinnamon Life Concierge"}
              </p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-foreground">{item.text}</p>
            </div>
          ))}
        </div>

        {error && (
          <p className="rounded border border-destructive p-3 text-sm text-destructive">
            Error: {error}
          </p>
        )}

        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask Cinnamon Life Concierge to plan or book your Sri Lanka itinerary..."
            className="flex-1 rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <button
            type="submit"
            disabled={isSending}
            className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-50"
          >
            {isSending ? "Planning..." : "Send"}
          </button>
        </form>
      </main>

      <ConsentDialog
        isOpen={isConsentOpen}
        onClose={() => setIsConsentOpen(false)}
        onConfirm={() => void handleConfirmConsent()}
        isWso2Ready={wso2Ready}
      />
    </div>
  );
}
