"use client";

import { FormEvent, useState } from "react";
import { CitizenPanel } from "@/components/CitizenPanel";
import { OfficerPanel } from "@/components/OfficerPanel";
import { OversightPanel } from "@/components/OversightPanel";
import {
  buildAuthFromToken,
  clearStoredAuth,
  isWso2Configured,
  saveStoredAuth,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

type TabId = "officer" | "citizen" | "oversight";

const TABS: Array<{ id: TabId; label: string }> = [
  { id: "officer", label: "Officer Command" },
  { id: "citizen", label: "Citizen Assistant" },
  { id: "oversight", label: "Oversight Dashboard" },
];

export default function Home() {
  const [activeTab, setActiveTab] = useState<TabId>("officer");
  const auth = useStoredAuth();
  const [showManualToken, setShowManualToken] = useState(false);
  const [manualToken, setManualToken] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  async function handleLogin() {
    setAuthError(null);
    try {
      await startOAuthLogin();
    } catch (err: unknown) {
      setAuthError(err instanceof Error ? err.message : "Failed to start WSO2 sign-in");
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
    setAuthError(null);
  }

  function handleSignOut() {
    clearStoredAuth();
  }

  const wso2Ready = isWso2Configured();

  return (
    <div className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 p-6">
      <header className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-4">
        <div>
          <p className="font-mono text-xs uppercase tracking-widest text-muted-foreground">
            Sovereign Government Zone
          </p>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">CeylonGate</h1>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {auth ? (
            <>
              <span className="rounded border border-border bg-surface px-2.5 py-1 font-mono text-xs text-success">
                Signed in: {auth.subject}
              </span>
              <button
                type="button"
                onClick={handleSignOut}
                className="rounded border border-border px-3 py-1.5 text-sm font-medium text-foreground"
              >
                Sign Out
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => void handleLogin()}
              disabled={!wso2Ready}
              className="rounded-md bg-accent px-4 py-1.5 text-sm font-medium text-accent-foreground disabled:opacity-50"
            >
              Sign In with WSO2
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

      {authError && (
        <p className="rounded border border-destructive p-3 text-sm text-destructive">
          Auth error: {authError}
        </p>
      )}

      {showManualToken && (
        <form
          onSubmit={handleSaveManualToken}
          className="flex flex-wrap gap-2 rounded-lg border border-border bg-surface p-4"
        >
          <input
            type="password"
            value={manualToken}
            onChange={(event) => setManualToken(event.target.value)}
            placeholder="Paste a WSO2 JWT access token for local testing..."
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

      <div
        role="tablist"
        aria-label="CeylonGate workspaces"
        className="flex overflow-x-auto border-b border-border"
      >
        {TABS.map((tab) => (
          <button
            key={tab.id}
            id={`tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className="flex-none px-4 py-2.5 text-sm font-medium text-muted-foreground"
          >
            {tab.label}
          </button>
        ))}
      </div>

      <main className="flex-1">
        <div role="tabpanel" aria-labelledby="tab-officer" hidden={activeTab !== "officer"}>
          <OfficerPanel token={auth?.accessToken ?? null} />
        </div>
        <div role="tabpanel" aria-labelledby="tab-citizen" hidden={activeTab !== "citizen"}>
          <CitizenPanel token={auth?.accessToken ?? null} />
        </div>
        <div role="tabpanel" aria-labelledby="tab-oversight" hidden={activeTab !== "oversight"}>
          <OversightPanel token={auth?.accessToken ?? null} />
        </div>
      </main>
    </div>
  );
}
