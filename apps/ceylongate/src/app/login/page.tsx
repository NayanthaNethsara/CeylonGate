"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Lock,
  MessageSquare,
  Radio,
  ShieldCheck,
} from "lucide-react";
import { SovereignOrb } from "@/components/SovereignOrb";
import { AlertBanner, StatusBadge } from "@/components/ui";
import { isWso2Configured, sanitizeReturnTo, startOAuthLogin, useStoredAuth } from "@/lib/auth";

const WORKSPACE_CAPABILITIES = [
  {
    title: "Citizen Assistant (LKR 0)",
    description: "Free Sinhala, Tamil, and English voice and document photo verification.",
    icon: MessageSquare,
  },
  {
    title: "Officer Command",
    description: "Publish live operational directives across Wildlife and Railways registries.",
    icon: Radio,
  },
  {
    title: "PDPA Oversight Ledger",
    description: "Inspect immutable dual-identity audit trails, permits, PNRs, and revenue.",
    icon: Activity,
  },
] as const;

function resolveWorkspaceLabel(nextPath: string): string {
  if (nextPath.includes("tab=citizen")) {
    return "Continuing to Citizen Assistant";
  }
  if (nextPath.includes("tab=oversight")) {
    return "Continuing to Oversight Dashboard";
  }
  if (nextPath.includes("tab=officer")) {
    return "Continuing to Officer Command";
  }
  return "Continuing to Sovereign Console";
}

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const auth = useStoredAuth();
  const [isRedirecting, setIsRedirecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nextPath = sanitizeReturnTo(searchParams.get("next"), "/portal");
  const isExpiredReason = searchParams.get("reason") === "expired";
  const wso2Ready = isWso2Configured();

  useEffect(() => {
    if (auth) {
      router.replace(nextPath);
    }
  }, [auth, nextPath, router]);

  async function handleSignIn() {
    setError(null);
    setIsRedirecting(true);
    try {
      await startOAuthLogin(nextPath);
    } catch (err: unknown) {
      setIsRedirecting(false);
      setError(err instanceof Error ? err.message : "Unable to start sign-in");
    }
  }

  return (
    <div className="flex min-h-screen flex-1 flex-col">
      <header className="border-b border-border bg-glass-surface backdrop-blur-xl">
        <div className="mx-auto flex w-full max-w-5xl items-center justify-between gap-4 px-6 py-3.5">
          <Link href="/" className="flex items-center gap-3">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-2xs">
              <ShieldCheck aria-hidden="true" className="h-5 w-5" />
            </span>
            <span className="text-base font-semibold tracking-tight text-foreground">
              CeylonGate
            </span>
          </Link>

          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
          >
            <ArrowLeft aria-hidden="true" className="h-3.5 w-3.5" />
            <span>Back to Overview</span>
          </Link>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-5xl flex-1 items-center justify-center px-6 py-10">
        <div className="grid w-full items-center gap-8 lg:grid-cols-12">
          <section className="rounded-3xl border border-border bg-glass-surface p-7 shadow-sm backdrop-blur-xl sm:p-9 lg:col-span-7">
            <div className="flex items-center gap-4">
              <SovereignOrb
                size="md"
                active={isRedirecting}
                ariaLabel="CeylonGate Sovereign Digital Identity"
              />
              <div>
                <p className="font-mono text-[11px] uppercase tracking-wider text-accent">
                  ශ්‍රී ලංකා · இலங்கை · Sovereign Digital ID
                </p>
                <h1 className="font-display mt-1 text-3xl leading-tight tracking-tight text-foreground sm:text-4xl">
                  Sign in to CeylonGate.
                </h1>
              </div>
            </div>

            <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
              Authenticate once through Sri Lanka&apos;s governed OAuth 2.1 identity plane to access
              the Citizen Assistant, Officer Command, or PDPA Oversight Dashboard.
            </p>

            <div className="mt-5">
              <StatusBadge tone="accent" dot>
                {resolveWorkspaceLabel(nextPath)}
              </StatusBadge>
            </div>

            {isExpiredReason && (
              <div className="mt-4">
                <AlertBanner tone="neutral">
                  Your session expired. Sign in again to continue.
                </AlertBanner>
              </div>
            )}

            {error && (
              <div className="mt-4">
                <AlertBanner tone="destructive">{error}</AlertBanner>
              </div>
            )}

            <div className="mt-6 space-y-3">
              <button
                type="button"
                onClick={() => void handleSignIn()}
                disabled={!wso2Ready || isRedirecting}
                className="inline-flex w-full items-center justify-center gap-2 rounded-2xl bg-accent px-5 py-3.5 text-sm font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-50"
              >
                {isRedirecting ? (
                  <>
                    <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                    <span>Redirecting to Identity Provider...</span>
                  </>
                ) : (
                  <>
                    <ShieldCheck aria-hidden="true" className="h-4 w-4" />
                    <span>Continue with Digital ID (WSO2)</span>
                    <ArrowRight aria-hidden="true" className="h-4 w-4" />
                  </>
                )}
              </button>

              {!wso2Ready && (
                <p className="text-center text-xs text-muted-foreground">
                  Sign-in is currently unavailable because the identity provider URL or client ID is
                  not configured.
                </p>
              )}
            </div>

            <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-border pt-5 text-xs text-muted-foreground">
              <span className="inline-flex items-center gap-1.5">
                <Lock aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
                OAuth 2.1 + PKCE
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5 text-success" />
                Zero password stored by CeylonGate
              </span>
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck aria-hidden="true" className="h-3.5 w-3.5 text-accent-secondary" />
                PDPA 2027 audited access
              </span>
            </div>
          </section>

          <aside className="space-y-3 lg:col-span-5">
            {WORKSPACE_CAPABILITIES.map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="flex items-start gap-3.5 rounded-2xl border border-border bg-surface p-4 shadow-2xs"
                >
                  <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
                    <Icon aria-hidden="true" className="h-4 w-4" />
                  </span>
                  <div>
                    <h2 className="text-sm font-semibold text-foreground">{item.title}</h2>
                    <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                      {item.description}
                    </p>
                  </div>
                </div>
              );
            })}
          </aside>
        </div>
      </main>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <main className="flex flex-1 items-center justify-center p-6">
          <div className="inline-flex items-center gap-2 rounded-2xl border border-border bg-surface px-4 py-3 text-sm text-muted-foreground shadow-xs">
            <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin text-accent" />
            <span>Preparing sign-in...</span>
          </div>
        </main>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
