"use client";

import { Database, Globe, Wrench } from "lucide-react";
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

function TraceIcon({ kind }: { kind: ProtocolTraceItem["kind"] }) {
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

  return (
    <div className="mt-3 border-t border-border pt-2.5">
      <p className="mb-1.5 font-mono text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
        Verified Protocol Trace ({steps.length})
      </p>
      <div className="flex flex-wrap gap-1.5">
        {steps.map((step, index) => (
          <span
            key={`${step.kind}-${step.name}-${index}`}
            title={step.detail || step.name}
            className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-mono text-[11px] font-medium ${KIND_CLASSES[step.kind]}`}
          >
            <TraceIcon kind={step.kind} />
            <span>{KIND_LABELS[step.kind]}:</span>
            <span>{step.name}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
