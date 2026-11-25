import { Suspense } from "react";
import { Loader2 } from "lucide-react";
import { PortalWorkspace } from "@/components/PortalWorkspace";

export default function PortalPage() {
  return (
    <Suspense
      fallback={
        <main className="flex flex-1 items-center justify-center p-6">
          <div className="inline-flex items-center gap-2 rounded-2xl border border-border bg-surface px-4 py-3 text-sm text-muted-foreground shadow-xs">
            <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin text-accent" />
            <span>Loading Sovereign Console...</span>
          </div>
        </main>
      }
    >
      <PortalWorkspace />
    </Suspense>
  );
}
