"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  Info,
  Loader2,
  ShieldCheck,
} from "lucide-react";
import {
  isWso2Configured,
  REQUESTED_PUBLIC_SCOPES,
  sanitizeReturnTo,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";

const SCOPE_DETAILS: Record<string, string> = {
  "mcp:read_wildlife": "Read live Yala National Park block openings and closures",
  "mcp:read_trains": "Search Sri Lanka Railways seat availability and schedules",
  "mcp:book_train": "Reserve guest railway seats under delegated consent",
  "mcp:issue_permit": "Issue wildlife safari permits for your itinerary",
};

function ConciergeLoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const auth = useStoredAuth();
  const [isRedirecting, setIsRedirecting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const nextPath = sanitizeReturnTo(searchParams.get("next"), "/");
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
      setError(err instanceof Error ? err.message : "Unable to start delegated sign-in");
    }
  }

  return (
    <div className="flex min-h-screen flex-1 flex-col">
      <header className="border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-4xl items-center justify-between gap-4 px-6 py-3.5">
          <Link href="/" className="flex items-center gap-3">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-accent/25 bg-accent-soft text-accent shadow-2xs">
              <Compass aria-hidden="true" className="h-5 w-5" />
            </span>
            <span className="text-base font-semibold tracking-tight text-foreground">
              Cinnamon Life Concierge
            </span>
          </Link>

          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
          >
            <ArrowLeft aria-hidden="true" className="h-3.5 w-3.5" />
            <span>Back to Concierge</span>
          </Link>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-2xl flex-1 items-center justify-center px-6 py-10">
        <section className="w-full rounded-3xl border border-border bg-surface p-7 shadow-sm sm:p-9">
          <div className="flex items-start gap-3.5">
            <span className="inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
              <Compass aria-hidden="true" className="h-5 w-5" />
            </span>
            <div>
              <p className="font-mono text-[11px] uppercase tracking-wider text-accent">
                Delegated Travel Authorization
              </p>
              <h1 className="mt-1 text-2xl font-semibold tracking-tight text-foreground">
                Sign in to Cinnamon Life Concierge
              </h1>
            </div>
          </div>

          <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
            Approve short-lived, scoped access so Cinnamon Life Concierge can verify ETA
            eligibility, check live Sri Lankan park and railway openings, and complete bookings on
            your behalf.
          </p>

          {isExpiredReason && (
            <div
              role="status"
              className="mt-4 flex items-start gap-2.5 rounded-xl border border-border bg-surface-elevated px-3.5 py-2.5 text-xs text-muted-foreground"
            >
              <Info aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
              <p>Your session expired. Sign in again to continue planning your itinerary.</p>
            </div>
          )}

          {error && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2.5 rounded-xl border border-destructive/30 bg-destructive-soft px-3.5 py-2.5 text-xs text-destructive"
            >
              <AlertCircle aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
              <p>{error}</p>
            </div>
          )}

          <div className="mt-5 rounded-2xl border border-border bg-background p-4">
            <p className="font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground">
              Permitted Public Capabilities
            </p>
            <ul className="mt-3 space-y-2.5">
              {REQUESTED_PUBLIC_SCOPES.map((scope) => (
                <li key={scope} className="flex items-start gap-2.5">
                  <CheckCircle2
                    aria-hidden="true"
                    className="mt-0.5 h-4 w-4 shrink-0 text-success"
                  />
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-foreground">
                      {SCOPE_DETAILS[scope] ?? scope}
                    </p>
                    <p className="font-mono text-[11px] text-muted-foreground">{scope}</p>
                  </div>
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-4 flex items-start gap-2.5 rounded-2xl border border-border bg-surface-elevated p-3.5 text-xs text-muted-foreground">
            <ShieldCheck aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <p>
              Internal ministry databases remain strictly off-limits. Confirmed commercial bookings
              incur a metered partner fee of LKR 50 on the government ledger.
            </p>
          </div>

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
                  <span>Redirecting to Sign-In...</span>
                </>
              ) : (
                <>
                  <ShieldCheck aria-hidden="true" className="h-4 w-4" />
                  <span>Sign In & Approve Access</span>
                  <ArrowRight aria-hidden="true" className="h-4 w-4" />
                </>
              )}
            </button>

            {!wso2Ready && (
              <p className="text-center text-xs text-muted-foreground">
                Sign-in is currently unavailable because the identity provider configuration is
                missing.
              </p>
            )}
          </div>
        </section>
      </main>
    </div>
  );
}

export default function ConciergeLoginPage() {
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
      <ConciergeLoginContent />
    </Suspense>
  );
}
