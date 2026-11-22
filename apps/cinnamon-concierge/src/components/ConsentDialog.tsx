"use client";

import { useEffect, useRef } from "react";
import { REQUESTED_PUBLIC_SCOPES } from "@/lib/auth";

interface ConsentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  isWso2Ready: boolean;
}

export function ConsentDialog({ isOpen, onClose, onConfirm, isWso2Ready }: ConsentDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    if (isOpen && !dialog.open) {
      dialog.showModal();
    } else if (!isOpen && dialog.open) {
      dialog.close();
    }
  }, [isOpen]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby="consent-dialog-title"
      onClose={onClose}
      className="m-auto w-full max-w-lg rounded-lg border border-border bg-surface p-6 text-foreground"
    >
      <h2 id="consent-dialog-title" className="text-lg font-semibold text-foreground">
        Approve Scoped Government Access (WSO2 OAuth 2.1)
      </h2>
      <p className="mt-2 text-sm text-muted-foreground">
        Cinnamon Life Concierge requests short-lived, delegated access on your behalf via
        CeylonGate. Every booking is audited with both your identity and the Cinnamon Life agent ID.
      </p>

      <div className="mt-4 rounded-md border border-border bg-background p-4">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          Requested Public MCP Scopes
        </p>
        <ul className="mt-2 space-y-1.5 font-mono text-xs text-foreground">
          {REQUESTED_PUBLIC_SCOPES.map((scope) => (
            <li key={scope}>{scope}</li>
          ))}
        </ul>
      </div>

      <p className="mt-3 text-xs text-muted-foreground">
        Internal ministry databases remain strictly off-limits. Confirmed commercial bookings incur
        a metered B2B fee of LKR 50 on the government ledger.
      </p>

      <div className="mt-6 flex justify-end gap-3">
        <button
          type="button"
          autoFocus
          onClick={onClose}
          className="rounded border border-border px-4 py-2 text-sm font-medium text-foreground"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={!isWso2Ready}
          className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-50"
        >
          Continue to WSO2 Consent
        </button>
      </div>
    </dialog>
  );
}
