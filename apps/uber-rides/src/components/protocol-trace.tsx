import { Badge } from "@/components/ui/badge";
import type { TraceItem } from "@/lib/api";

const kindLabels: Record<TraceItem["kind"], string> = {
  mcp_tool: "MCP tool",
  event: "Gov event",
  refused: "Refused",
};

export function ProtocolTrace({ steps }: { steps: TraceItem[] }) {
  if (steps.length === 0) {
    return (
      <p className="text-xs text-muted-foreground">
        Calls to CeylonGate appear here as the agent makes them.
      </p>
    );
  }

  return (
    <ol className="flex flex-col gap-2 text-xs">
      {steps.map((step, index) => (
        <li key={`${step.kind}-${step.name}-${index}`} className="flex flex-col gap-0.5">
          <Badge
            variant={
              step.status === "error" || step.kind === "refused"
                ? "destructive"
                : step.kind === "event"
                  ? "default"
                  : "secondary"
            }
            className="font-mono text-[10px]"
          >
            {kindLabels[step.kind]} · {step.name}
          </Badge>
          <span className="text-muted-foreground">{step.detail}</span>
        </li>
      ))}
    </ol>
  );
}
