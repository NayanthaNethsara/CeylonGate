"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { exchangeCodeForToken } from "@/lib/auth";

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
          router.replace("/");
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
        <section className="w-full max-w-md rounded-lg border border-border bg-surface p-6">
          <h1 className="text-lg font-semibold text-destructive">Authentication Error</h1>
          <p className="mt-2 text-sm text-muted-foreground">{activeError}</p>
          <Link
            href="/"
            className="mt-4 inline-block rounded border border-border px-4 py-2 text-sm font-medium text-foreground"
          >
            Return to Cinnamon Life Concierge
          </Link>
        </section>
      </main>
    );
  }

  return (
    <main className="flex flex-1 items-center justify-center p-6">
      <p className="text-sm text-muted-foreground">Completing WSO2 consent sign-in...</p>
    </main>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense
      fallback={
        <main className="flex flex-1 items-center justify-center p-6">
          <p className="text-sm text-muted-foreground">Completing WSO2 consent sign-in...</p>
        </main>
      }
    >
      <CallbackHandler />
    </Suspense>
  );
}
