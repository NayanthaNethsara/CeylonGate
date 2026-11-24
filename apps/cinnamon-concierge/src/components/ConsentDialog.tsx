"use client";

import { useEffect, useRef } from "react";
import { CheckCircle2, Info, ShieldCheck, X } from "lucide-react";
import { REQUESTED_PUBLIC_SCOPES } from "@/lib/auth";

interface ConsentDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  isWso2Ready: boolean;
}

const SCOPE_DESCRIPTIONS: Record<string, string> = {
  "mcp:read_wildlife": "Read live Yala National Park block openings and alerts",
  "mcp:read_trains": "Search Sri Lanka Railways seat availability and schedules",
  "mcp:book_train": "Book guest railway seats under delegated partner consent",
  "mcp:issue_permit": "Issue wildlife entry permits billed to your guest session",
};

let supportsDisplayTransition: boolean | undefined;

function canTransitionDisplay(): boolean {
  if (supportsDisplayTransition !== undefined) {
    return supportsDisplayTransition;
  }
  if (
    typeof window === "undefined" ||
    !window.CSS?.supports?.("transition-behavior", "allow-discrete") ||
    !document.body
  ) {
    return false;
  }
  const probe = document.createElement("div");
  probe.style.cssText = "transition: display 1s allow-discrete !important; display: block;";
  document.body.appendChild(probe);
  void getComputedStyle(probe).display;
  probe.style.display = "none";
  supportsDisplayTransition = getComputedStyle(probe).display === "block";
  probe.remove();
  return supportsDisplayTransition;
}

function supportsTopLayerExit(): boolean {
  return Boolean(
    typeof window !== "undefined" &&
    window.CSS?.supports?.("overlay", "auto") &&
    canTransitionDisplay(),
  );
}

async function closeTopLayer(dialog: HTMLDialogElement): Promise<void> {
  if (!dialog.open) {
    return;
  }
  if (!supportsTopLayerExit()) {
    dialog.setAttribute("data-closing", "");
    const animations = dialog.getAnimations({ subtree: true });
    if (animations.length > 0) {
      await Promise.race([
        Promise.allSettled(animations.map((animation) => animation.finished)),
        new Promise((resolve) => setTimeout(resolve, 2000)),
      ]);
    }
    if (!dialog.hasAttribute("data-closing")) {
      return;
    }
    dialog.removeAttribute("data-closing");
  }
  if (dialog.open) {
    dialog.close();
  }
}

export function ConsentDialog({ isOpen, onClose, onConfirm, isWso2Ready }: ConsentDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    if (isOpen) {
      dialog.removeAttribute("data-closing");
      if (!dialog.open) {
        dialog.showModal();
      }
    } else if (dialog.open) {
      void closeTopLayer(dialog);
    }
  }, [isOpen]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    function handleCancel(event: Event) {
      event.preventDefault();
      onClose();
    }
    function handleBackdropClick(event: MouseEvent) {
      if (!dialog || event.target !== dialog) {
        return;
      }
      const rect = dialog.getBoundingClientRect();
      const isInsideDialog =
        rect.top <= event.clientY &&
        event.clientY <= rect.top + rect.height &&
        rect.left <= event.clientX &&
        event.clientX <= rect.left + rect.width;
      if (!isInsideDialog) {
        onClose();
      }
    }

    dialog.addEventListener("cancel", handleCancel);
    const needsClickFallback = !("closedBy" in HTMLDialogElement.prototype);
    if (needsClickFallback) {
      dialog.addEventListener("click", handleBackdropClick);
    }
    return () => {
      dialog.removeEventListener("cancel", handleCancel);
      if (needsClickFallback) {
        dialog.removeEventListener("click", handleBackdropClick);
      }
    };
  }, [onClose]);

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: "any" } as Record<string, string>)}
      aria-labelledby="consent-dialog-title"
      onClose={onClose}
      className="m-auto w-full max-w-lg rounded-2xl border border-border bg-surface p-6 text-foreground shadow-xl"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
            <ShieldCheck aria-hidden="true" className="h-5 w-5" />
          </span>
          <div>
            <p className="font-mono text-[11px] uppercase tracking-wider text-accent">
              WSO2 OAuth 2.1
            </p>
            <h2 id="consent-dialog-title" className="text-lg font-semibold text-foreground">
              Approve Scoped Government Access
            </h2>
          </div>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close consent dialog"
          className="rounded-lg p-1.5 text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
        >
          <X aria-hidden="true" className="h-4 w-4" />
        </button>
      </div>

      <p className="mt-3 text-sm text-muted-foreground">
        Cinnamon Life Concierge requests short-lived, delegated access on your behalf via
        CeylonGate. Every booking is audited with both your identity and the Cinnamon Life agent ID.
      </p>

      <div className="mt-4 rounded-xl border border-border bg-background p-4">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
          Requested Public MCP Scopes
        </p>
        <ul className="mt-3 space-y-2.5">
          {REQUESTED_PUBLIC_SCOPES.map((scope) => (
            <li key={scope} className="flex items-start gap-2.5">
              <CheckCircle2 aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-success" />
              <div className="min-w-0">
                <p className="font-mono text-xs font-semibold text-foreground">{scope}</p>
                <p className="text-xs text-muted-foreground">
                  {SCOPE_DESCRIPTIONS[scope] ?? "Scoped CeylonGate public API permission"}
                </p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-border bg-surface-elevated p-3 text-xs text-muted-foreground">
        <Info aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
        <p>
          Internal ministry databases remain strictly off-limits. Confirmed commercial bookings
          incur a metered B2B fee of LKR 50 on the government ledger.
        </p>
      </div>

      <div className="mt-6 flex justify-end gap-3">
        <button
          type="button"
          autoFocus
          onClick={onClose}
          className="rounded-xl border border-border bg-background px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-surface-elevated"
        >
          Cancel
        </button>
        <button
          type="button"
          onClick={onConfirm}
          disabled={!isWso2Ready}
          className="rounded-xl bg-accent px-4 py-2 text-sm font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          Continue to WSO2 Consent
        </button>
      </div>
    </dialog>
  );
}
