"use client";

import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { useStoredAuth } from "@/lib/auth";

export function LandingAuthActions() {
  const auth = useStoredAuth();

  return (
    <div className="flex items-center gap-2.5">
      {auth ? (
        <span
          className="hidden items-center gap-1.5 rounded-full border border-success/25 bg-success-soft px-3 py-1 text-xs font-medium text-success sm:inline-flex"
          title={auth.email ?? auth.displayName}
        >
          <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
          <span className="max-w-32 truncate">{auth.displayName}</span>
        </span>
      ) : (
        <Link
          href="/login"
          className="inline-flex items-center rounded-xl border border-border bg-surface px-3.5 py-2 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
        >
          Sign In
        </Link>
      )}
      <Link
        href="/portal"
        className="inline-flex items-center gap-1.5 rounded-xl bg-accent px-4 py-2 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
      >
        <span>{auth ? "Open Console" : "Launch Console"}</span>
        <ArrowRight aria-hidden="true" className="h-3.5 w-3.5" />
      </Link>
    </div>
  );
}
