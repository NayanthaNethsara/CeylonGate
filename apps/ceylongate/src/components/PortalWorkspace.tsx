"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import {
  Activity,
  ArrowLeft,
  LogOut,
  MessageSquare,
  Radio,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { CitizenPanel } from "@/components/CitizenPanel";
import { OfficerPanel } from "@/components/OfficerPanel";
import { OversightPanel } from "@/components/OversightPanel";
import { StatusBadge } from "@/components/ui";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";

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

function resolveInitialTab(rawTab: string | null): TabId {
  if (rawTab === "citizen" || rawTab === "oversight" || rawTab === "officer") {
    return rawTab;
  }
  return "officer";
}

export function PortalWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [activeTab, setActiveTab] = useState<TabId>(() =>
    resolveInitialTab(searchParams.get("tab")),
  );
  const auth = useStoredAuth();

  function buildLoginHref(reason?: "expired"): string {
    const nextParam = encodeURIComponent(`/portal?tab=${activeTab}`);
    return reason === "expired"
      ? `/login?next=${nextParam}&reason=expired`
      : `/login?next=${nextParam}`;
  }

  function handleRequireSignIn(reason?: "expired") {
    if (reason === "expired") {
      clearStoredAuth();
    }
    router.push(buildLoginHref(reason));
  }

  function handleSignOut() {
    clearStoredAuth();
  }

  const currentTab = TABS.find((tab) => tab.id === activeTab) ?? TABS[0];
  const loginHref = buildLoginHref();
  const avatarInitial = auth?.displayName.trim().charAt(0).toUpperCase() || "U";

  return (
    <div className="flex min-h-screen flex-1 flex-col lg:flex-row">
      <aside className="hidden w-72 shrink-0 flex-col border-r border-border bg-glass-surface p-5 backdrop-blur-xl lg:flex">
        <Link href="/" className="flex items-center gap-3 px-1">
          <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
            <ShieldCheck aria-hidden="true" className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-base font-semibold tracking-tight text-foreground">CeylonGate</h1>
            <p className="font-mono text-[11px] uppercase tracking-wider text-accent">
              Sovereign DPI
            </p>
          </div>
        </Link>

        <Link
          href="/"
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-border bg-background/80 px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <ArrowLeft aria-hidden="true" className="h-3.5 w-3.5" />
          <span>Overview</span>
        </Link>

        <nav aria-label="Workspaces" className="mt-6 space-y-1.5">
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

        <div className="mt-auto space-y-3 rounded-2xl border border-border bg-background p-3.5">
          {auth ? (
            <>
              <div className="flex items-center gap-2.5">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/25 bg-accent-soft font-mono text-xs font-semibold text-accent">
                  {avatarInitial}
                </span>
                <div className="min-w-0 flex-1">
                  <p
                    className="truncate text-xs font-semibold text-foreground"
                    title={auth.displayName}
                  >
                    {auth.displayName}
                  </p>
                  {auth.email && auth.email !== auth.displayName && (
                    <p className="truncate text-[11px] text-muted-foreground" title={auth.email}>
                      {auth.email}
                    </p>
                  )}
                </div>
              </div>
              <button
                type="button"
                onClick={handleSignOut}
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
              >
                <LogOut aria-hidden="true" className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </>
          ) : (
            <Link
              href={loginHref}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-accent px-3 py-2 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
            >
              <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5" />
              Sign In
            </Link>
          )}
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-border bg-glass-surface backdrop-blur-xl">
          <div className="mx-auto flex w-full max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3.5">
            <div className="flex items-center gap-3">
              <Link
                href="/"
                aria-label="Back to CeylonGate Overview"
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent lg:hidden"
              >
                <ShieldCheck aria-hidden="true" className="h-4 w-4" />
              </Link>
              <div>
                <h2 className="font-display text-2xl leading-none tracking-tight text-foreground">
                  {currentTab.label}
                </h2>
                <p className="mt-1 text-xs text-muted-foreground">{currentTab.subtitle}</p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 lg:hidden">
              <Link
                href="/"
                className="inline-flex items-center gap-1 rounded-lg border border-border bg-surface px-2.5 py-1.5 text-xs font-medium text-muted-foreground"
              >
                <ArrowLeft aria-hidden="true" className="h-3 w-3" />
                Overview
              </Link>
              {auth ? (
                <>
                  <StatusBadge tone="success" dot>
                    {auth.displayName}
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
                <Link
                  href={loginHref}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-xs font-medium text-accent-foreground"
                >
                  Sign In
                </Link>
              )}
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
          <div role="tabpanel" aria-labelledby="tab-officer" hidden={activeTab !== "officer"}>
            <OfficerPanel
              token={auth?.accessToken ?? null}
              onSignIn={() => handleRequireSignIn()}
              onSessionExpired={() => handleRequireSignIn("expired")}
            />
          </div>
          <div role="tabpanel" aria-labelledby="tab-citizen" hidden={activeTab !== "citizen"}>
            <CitizenPanel
              token={auth?.accessToken ?? null}
              onSignIn={() => handleRequireSignIn()}
              onSessionExpired={() => handleRequireSignIn("expired")}
            />
          </div>
          <div role="tabpanel" aria-labelledby="tab-oversight" hidden={activeTab !== "oversight"}>
            <OversightPanel
              token={auth?.accessToken ?? null}
              onSignIn={() => handleRequireSignIn()}
              onSessionExpired={() => handleRequireSignIn("expired")}
            />
          </div>
        </main>
      </div>
    </div>
  );
}
