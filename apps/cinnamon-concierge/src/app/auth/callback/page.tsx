"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AlertCircle, Compass, Loader2 } from "lucide-react";
import { consumeReturnTo, exchangeCodeForToken } from "@/lib/auth";

function CallbackHandler() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [exchangeError, setExchangeError] = useState<string | null>(null);

  const errorParam = searchParams.get("error_description") ?? searchParams.get("error");
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const validationError =
    errorParam ?? (!code || !state ? "Missing authorization code or state parameter" : null);

  useEffect(() => {
    if (validationError || !code || !state) {
      return;
    }
    let cancelled = false;
    exchangeCodeForToken(code, state)
      .then(() => {
        if (!cancelled) {
          router.replace(consumeReturnTo("/"));
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setExchangeError(err instanceof Error ? err.message : "OAuth callback failed");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [code, router, state, validationError]);

  const activeError = validationError ?? exchangeError;

  if (activeError) {
    return (
      <main className="flex flex-1 items-center justify-center p-6">
        <section className="w-full max-w-md rounded-2xl border border-destructive/30 bg-surface p-6 shadow-sm">
          <div className="flex items-center gap-3">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-destructive-soft text-destructive">
              <AlertCircle aria-hidden="true" className="h-5 w-5" />
            </span>
            <h1 className="text-lg font-semibold text-foreground">Authentication Error</h1>
          </div>
          <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{activeError}</p>
          <div className="mt-5 flex flex-wrap items-center gap-2.5">
            <Link
              href="/login"
              className="inline-flex items-center rounded-xl bg-accent px-4 py-2 text-sm font-medium text-accent-foreground transition-opacity hover:opacity-90"
            >
              Try Signing In Again
            </Link>
            <Link
              href="/"
              className="inline-flex items-center rounded-xl border border-border bg-background px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-surface-elevated"
            >
              Return to Concierge
            </Link>
          </div>
        </section>
      </main>
    );
  }

  return (
    <main className="flex flex-1 items-center justify-center p-6">
      <section className="w-full max-w-sm rounded-2xl border border-border bg-surface p-6 text-center shadow-sm">
        <span className="mx-auto inline-flex h-11 w-11 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent">
          <Compass aria-hidden="true" className="h-5 w-5" />
        </span>
        <h1 className="mt-4 text-base font-semibold text-foreground">Cinnamon Life Concierge</h1>
        <div className="mt-2 flex items-center justify-center gap-2 text-sm text-muted-foreground">
          <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin text-accent" />
          <span>Completing WSO2 consent sign-in...</span>
        </div>
      </section>
    </main>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <main className="flex flex-1 items-center justify-center p-6">
          <section className="w-full max-w-sm rounded-2xl border border-border bg-surface p-6 text-center shadow-sm">
            <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
              <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin text-accent" />
              <span>Completing WSO2 consent sign-in...</span>
            </div>
          </section>
        </main>
      }
    >
      <CallbackHandler />
    </Suspense>
  );
}
