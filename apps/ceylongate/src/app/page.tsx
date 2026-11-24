"use client";

import { FormEvent, useEffect, useState } from "react";
import {
  Activity,
  KeyRound,
  LogOut,
  MessageSquare,
  Radio,
  Server,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { CitizenPanel } from "@/components/CitizenPanel";
import { OfficerPanel } from "@/components/OfficerPanel";
import { OversightPanel } from "@/components/OversightPanel";
import { ThemeToggle } from "@/components/ThemeToggle";
import { AlertBanner, StatusBadge } from "@/components/ui";
import { AGENTS_GOV_URL, fetchServiceHealth, GATEWAY_URL, type ServiceHealth } from "@/lib/api";
import {
  buildAuthFromToken,
  clearStoredAuth,
  isWso2Configured,
  saveStoredAuth,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

type TabId = "officer" | "citizen" | "oversight";

const TABS: Array<{ id: TabId; label: string; subtitle: string; icon: LucideIcon }> = [
  {
    id: "officer",
    label: "Officer Command",
    subtitle: "Publish live operational directives and inspect ministry inventory",
    icon: Radio,
  },
  {
    id: "citizen",
    label: "Citizen Assistant",
    subtitle: "Free multilingual Sinhala, Tamil, and English citizen support",
    icon: MessageSquare,
  },
  {
    id: "oversight",
    label: "Oversight Dashboard",
    subtitle: "Immutable PDPA audit ledger, issued permits/PNRs, and LKR revenue",
    icon: Activity,
  },
];

export default function Home() {
  const [activeTab, setActiveTab] = useState<TabId>("officer");
  const auth = useStoredAuth();
  const [showManualToken, setShowManualToken] = useState(false);
  const [manualToken, setManualToken] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);
  const [gatewayOnline, setGatewayOnline] = useState<boolean | null>(null);
  const [agentsHealth, setAgentsHealth] = useState<ServiceHealth | null>(null);
  const [agentsOffline, setAgentsOffline] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchServiceHealth(GATEWAY_URL)
      .then(() => {
        if (!cancelled) {
          setGatewayOnline(true);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setGatewayOnline(false);
        }
      });

    fetchServiceHealth(AGENTS_GOV_URL)
      .then((health) => {
        if (!cancelled) {
          setAgentsHealth(health);
          setAgentsOffline(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAgentsOffline(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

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
  const currentTab = TABS.find((tab) => tab.id === activeTab) ?? TABS[0];

  return (
    <div className="flex min-h-screen flex-1 flex-col lg:flex-row">
      <aside className="hidden w-72 shrink-0 flex-col border-r border-border bg-surface/85 p-5 backdrop-blur-md lg:flex">
        <div className="flex items-center justify-between gap-2 px-1">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
              <ShieldCheck aria-hidden="true" className="h-5 w-5" />
            </span>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-foreground">CeylonGate</h1>
              <p className="font-mono text-[11px] uppercase tracking-wider text-accent">
                Sovereign DPI
              </p>
            </div>
          </div>
          <ThemeToggle />
        </div>

        <nav aria-label="Workspaces" className="mt-8 space-y-1.5">
          <p className="px-2.5 pb-1 font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
            Workspaces
          </p>
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isSelected = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                aria-current={isSelected ? "page" : undefined}
                onClick={() => setActiveTab(tab.id)}
                className={
                  isSelected
                    ? "flex w-full items-center gap-3 rounded-xl border border-accent/25 bg-accent-soft px-3 py-2.5 text-left text-sm font-medium text-accent shadow-2xs"
                    : "flex w-full items-center gap-3 rounded-xl border border-transparent px-3 py-2.5 text-left text-sm font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                }
              >
                <Icon aria-hidden="true" className="h-4 w-4 shrink-0" />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="mt-8 rounded-xl border border-border bg-background/85 p-3.5">
          <div className="flex items-center gap-2 text-xs font-medium text-foreground">
            <Server aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
            <span>Sovereign Mesh</span>
          </div>
          <ul className="mt-2.5 space-y-2 font-mono text-[11px] text-muted-foreground">
            <li className="flex items-center justify-between gap-2">
              <span>MCP Gateway</span>
              <span
                className={
                  gatewayOnline === true
                    ? "text-success"
                    : gatewayOnline === false
                      ? "text-destructive"
                      : "text-muted-foreground"
                }
              >
                {gatewayOnline === true
                  ? "Online"
                  : gatewayOnline === false
                    ? "Offline"
                    : "Checking"}
              </span>
            </li>
            <li className="flex items-center justify-between gap-2">
              <span>Gov Agents</span>
              <span
                className={
                  agentsHealth
                    ? "text-success"
                    : agentsOffline
                      ? "text-destructive"
                      : "text-muted-foreground"
                }
              >
                {agentsHealth ? "Online" : agentsOffline ? "Offline" : "Checking"}
              </span>
            </li>
            {agentsHealth?.llm_model && (
              <li className="flex items-center justify-between gap-2 border-t border-border pt-2">
                <span>Model</span>
                <span className="truncate text-foreground" title={agentsHealth.llm_model}>
                  {agentsHealth.llm_model}
                </span>
              </li>
            )}
          </ul>
        </div>

        <div className="mt-auto space-y-2.5 rounded-xl border border-border bg-background p-3.5">
          <div className="flex items-center justify-between gap-2">
            <span className="font-mono text-[11px] uppercase tracking-wider text-muted-foreground">
              WSO2 Identity
            </span>
            <StatusBadge tone={auth ? "success" : "neutral"} dot>
              {auth ? `${auth.scopes.length} scopes` : "Guest"}
            </StatusBadge>
          </div>
          {auth ? (
            <>
              <p className="truncate font-mono text-xs text-foreground" title={auth.subject}>
                {auth.subject}
              </p>
              <button
                type="button"
                onClick={handleSignOut}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
              >
                <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => void handleLogin()}
              disabled={!wso2Ready}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-accent px-3 py-2 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-50"
            >
              <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
              Sign In with WSO2
            </button>
          )}
          <button
            type="button"
            onClick={() => setShowManualToken((prev) => !prev)}
            aria-expanded={showManualToken}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
          >
            <KeyRound aria-hidden="true" className="h-3.5 w-3.5" />
            {showManualToken ? "Hide Token Input" : "Paste Bearer Token"}
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-border bg-background/85 backdrop-blur-md">
          <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3.5">
            <div className="flex items-center gap-3">
              <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent lg:hidden">
                <ShieldCheck aria-hidden="true" className="h-4 w-4" />
              </span>
              <div>
                <h2 className="text-base font-semibold tracking-tight text-foreground">
                  {currentTab.label}
                </h2>
                <p className="text-xs text-muted-foreground">{currentTab.subtitle}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 lg:hidden">
              <ThemeToggle />
              {auth ? (
                <>
                  <StatusBadge tone="success" dot>
                    {auth.scopes.length} scopes
                  </StatusBadge>
                  <button
                    type="button"
                    onClick={handleSignOut}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground"
                  >
                    <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  onClick={() => void handleLogin()}
                  disabled={!wso2Ready}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground disabled:opacity-50"
                >
                  Sign In
                </button>
              )}
              <button
                type="button"
                onClick={() => setShowManualToken((prev) => !prev)}
                aria-expanded={showManualToken}
                aria-label="Toggle manual bearer token input"
                className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs font-medium text-muted-foreground"
              >
                <KeyRound aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div
            role="tablist"
            aria-label="CeylonGate workspaces"
            className="flex gap-1 overflow-x-auto border-t border-border px-6 lg:hidden"
          >
            {TABS.map((tab) => {
              const Icon = tab.icon;
              const isSelected = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  id={`tab-${tab.id}`}
                  type="button"
                  role="tab"
                  aria-selected={isSelected}
                  onClick={() => setActiveTab(tab.id)}
                  className="inline-flex flex-none items-center gap-2 px-3 py-2.5 text-xs font-medium text-muted-foreground"
                >
                  <Icon aria-hidden="true" className="h-3.5 w-3.5" />
                  {tab.label}
                </button>
              );
            })}
          </div>
        </header>

        <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-5 px-6 py-6">
          {authError && <AlertBanner tone="destructive">Auth error: {authError}</AlertBanner>}

          {showManualToken && (
            <form
              onSubmit={handleSaveManualToken}
              className="flex flex-wrap items-center gap-2.5 rounded-xl border border-border bg-surface p-3.5 shadow-xs"
            >
              <input
                type="password"
                value={manualToken}
                onChange={(event) => setManualToken(event.target.value)}
                placeholder="Paste a WSO2 JWT access token for local testing..."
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
    </div>
  );
}
