"use client";

import { AlertCircle, CheckCircle2, ChevronRight, Database, Globe, Wrench } from "lucide-react";
import type { ProtocolTraceItem } from "@/lib/api";

const KIND_LABELS: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "A2A",
  mcp_resource: "MCP Resource",
  mcp_tool: "MCP Tool",
};

const KIND_CLASSES: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "border-accent/25 bg-accent-soft text-accent",
  mcp_resource: "border-border-strong bg-surface text-foreground",
  mcp_tool: "border-success/25 bg-success-soft text-success",
};

const ERROR_PILL_CLASS = "border-destructive/30 bg-destructive-soft text-destructive";

function TraceIcon({ kind, isError }: { kind: ProtocolTraceItem["kind"]; isError: boolean }) {
  if (isError) {
    return <AlertCircle aria-hidden="true" className="h-3 w-3 shrink-0" />;
  }
  if (kind === "a2a") {
    return <Globe aria-hidden="true" className="h-3 w-3 shrink-0" />;
  }
  if (kind === "mcp_resource") {
    return <Database aria-hidden="true" className="h-3 w-3 shrink-0" />;
  }
  return <Wrench aria-hidden="true" className="h-3 w-3 shrink-0" />;
}

export function ProtocolTrace({ steps }: { steps?: ProtocolTraceItem[] }) {
  if (!steps || steps.length === 0) {
    return null;
  }

  const errorCount = steps.filter((step) => step.status === "error").length;
  const hasErrors = errorCount > 0;
  const hasDetails = steps.some((step) => Boolean(step.detail));
  const summaryText = hasErrors
    ? `Verification issue · ${errorCount} ${errorCount === 1 ? "error" : "errors"}`
    : `Verified live · ${steps.length} ${steps.length === 1 ? "check" : "checks"}`;

  return (
    <details className="group mt-3 border-t border-border pt-2.5 text-xs">
      <summary className="inline-flex cursor-pointer list-none select-none items-center gap-1.5 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden="true"
          className="h-3.5 w-3.5 shrink-0 transition-transform group-open:rotate-90"
        />
        {hasErrors ? (
          <AlertCircle aria-hidden="true" className="h-3.5 w-3.5 shrink-0 text-destructive" />
        ) : (
          <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5 shrink-0 text-success" />
        )}
        <span className={hasErrors ? "text-destructive" : undefined}>{summaryText}</span>
      </summary>

      <div className="mt-2.5 space-y-2">
        <div className="flex flex-wrap gap-1.5">
          {steps.map((step, index) => {
            const isError = step.status === "error";
            return (
              <span
                key={`${step.kind}-${step.name}-${index}`}
                className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[11px] font-medium ${
                  isError ? ERROR_PILL_CLASS : KIND_CLASSES[step.kind]
                }`}
              >
                <TraceIcon kind={step.kind} isError={isError} />
                <span>{KIND_LABELS[step.kind]}:</span>
                <span>{step.name}</span>
                {isError && <span>(error)</span>}
              </span>
            );
          })}
        </div>

        {hasDetails && (
          <ul className="space-y-1 rounded-xl border border-border bg-background/80 p-2.5 font-mono text-[11px]">
            {steps.map((step, index) => (
              <li
                key={`detail-${step.kind}-${step.name}-${index}`}
                className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border/60 pb-1 last:border-b-0 last:pb-0"
              >
                <span className={step.status === "error" ? "text-destructive" : "text-foreground"}>
                  [{KIND_LABELS[step.kind]}] {step.name}
                  {step.status === "error" ? " (error)" : ""}
                </span>
                <span className="break-all text-muted-foreground">{step.detail || "-"}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </details>
  );
}
