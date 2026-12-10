import { AlertCircleIcon, CheckCircle2Icon, ChevronRightIcon } from "lucide-react";
import { cn } from "cn";
import type { ProtocolTraceItem } from "@/lib/api";

const kindLabels: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "A2A",
  mcp_resource: "MCP resource",
  mcp_tool: "MCP tool",
  fleet: "Fleet",
  event: "Gov event",
  agent: "Agent",
  workflow: "ADK workflow",
};

const kindDot: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "bg-primary",
  mcp_resource: "bg-svc-rail",
  mcp_tool: "bg-svc-rail",
  fleet: "bg-svc-fleet",
  event: "bg-brand",
  agent: "bg-success",
  workflow: "bg-foreground",
};

export function ProtocolTrace({
  steps,
  defaultOpen = false,
}: {
  steps?: ProtocolTraceItem[];
  defaultOpen?: boolean;
}) {
  if (!steps || steps.length === 0) {
    return null;
  }

  const errorCount = steps.filter((step) => step.status === "error").length;
  const summary =
    errorCount > 0
      ? `Verification issue · ${errorCount} ${errorCount === 1 ? "error" : "errors"}`
      : `Verified live · ${steps.length} ${steps.length === 1 ? "check" : "checks"}`;

  return (
    <details open={defaultOpen} className="group mt-4 border-t border-border/60 pt-3 text-xs">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 rounded-full py-0.5 pr-2 text-muted-foreground select-none hover:text-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRightIcon
          aria-hidden="true"
          className="size-3.5 transition-transform group-open:rotate-90"
        />
        {errorCount > 0 ? (
          <AlertCircleIcon aria-hidden="true" className="size-3.5 text-destructive" />
        ) : (
          <CheckCircle2Icon aria-hidden="true" className="size-3.5 text-success" />
        )}
        <span className={cn("font-medium", errorCount > 0 && "text-destructive")}>{summary}</span>
      </summary>
      <ol className="relative mt-3 ml-1.5 flex flex-col gap-2.5 border-l border-border pl-4">
        {steps.map((step, index) => {
          const isError = step.status === "error";
          return (
            <li key={`${step.kind}-${step.name}-${index}`} className="relative">
              <span
                aria-hidden="true"
                className={cn(
                  "absolute top-1.5 -left-[1.3rem] size-2 rounded-full ring-2 ring-card",
                  isError ? "bg-destructive" : kindDot[step.kind],
                )}
              />
              <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
                <span
                  className={cn(
                    "rounded-md px-1.5 py-0.5 font-mono text-[10px] font-medium",
                    isError
                      ? "bg-destructive/10 text-destructive"
                      : step.kind === "a2a"
                        ? "bg-brand-soft text-foreground"
                        : "bg-secondary text-secondary-foreground",
                  )}
                >
                  {kindLabels[step.kind]}
                </span>
                <span className="font-mono text-[11px] text-foreground">{step.name}</span>
              </div>
              {step.detail && (
                <p className="mt-0.5 leading-relaxed text-muted-foreground">{step.detail}</p>
              )}
            </li>
          );
        })}
      </ol>
    </details>
  );
}
