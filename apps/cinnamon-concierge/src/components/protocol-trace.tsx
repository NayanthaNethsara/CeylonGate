import { AlertCircleIcon, CheckCircle2Icon, ChevronRightIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { ProtocolTraceItem } from "@/lib/api";

const kindLabels: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "A2A",
  mcp_resource: "MCP resource",
  mcp_tool: "MCP tool",
  fleet: "Fleet",
  event: "Gov event",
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
    <details open={defaultOpen} className="group mt-3 border-t border-border/40 pt-2.5 text-xs">
      <summary className="inline-flex cursor-pointer list-none items-center gap-1.5 text-muted-foreground select-none hover:text-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRightIcon
          aria-hidden="true"
          className="size-3.5 transition-transform group-open:rotate-90"
        />
        {errorCount > 0 ? (
          <AlertCircleIcon aria-hidden="true" className="size-3.5 text-destructive" />
        ) : (
          <CheckCircle2Icon aria-hidden="true" className="size-3.5 text-success" />
        )}
        <span className={errorCount > 0 ? "text-destructive" : undefined}>{summary}</span>
      </summary>
      <ul className="mt-2.5 flex flex-col gap-1.5">
        {steps.map((step, index) => (
          <li
            key={`${step.kind}-${step.name}-${index}`}
            className="flex flex-wrap items-start gap-2"
          >
            <Badge
              variant={
                step.status === "error"
                  ? "destructive"
                  : step.kind === "a2a"
                    ? "default"
                    : "secondary"
              }
              className="font-mono text-[10px]"
            >
              {kindLabels[step.kind]} · {step.name}
            </Badge>
            {step.detail && <span className="text-muted-foreground">{step.detail}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}
