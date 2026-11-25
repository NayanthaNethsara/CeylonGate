"use client";

import { useEffect, useState } from "react";
import { Globe, Lock, Server, TrainFront, Trees } from "lucide-react";
import { SovereignOrb } from "@/components/SovereignOrb";
import { StatusBadge } from "@/components/ui";
import {
  AGENTS_GOV_URL,
  fetchServiceHealth,
  fetchTrains,
  fetchYalaBlocks,
  GATEWAY_URL,
  type ParkBlock,
  type ServiceHealth,
  type TrainSchedule,
} from "@/lib/api";

const PREVIEW_BLOCKS: Array<Pick<ParkBlock, "block_code" | "status">> = [
  { block_code: "Yala-1", status: "OPEN" },
  { block_code: "Yala-2", status: "OPEN" },
  { block_code: "Yala-5", status: "OPEN" },
];

export function LiveMeshShowcase() {
  const [gatewayOnline, setGatewayOnline] = useState<boolean | null>(null);
  const [agentsHealth, setAgentsHealth] = useState<ServiceHealth | null>(null);
  const [blocks, setBlocks] = useState<ParkBlock[] | null>(null);
  const [trains, setTrains] = useState<TrainSchedule[] | null>(null);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      fetchServiceHealth(GATEWAY_URL),
      fetchServiceHealth(AGENTS_GOV_URL),
      fetchYalaBlocks(),
      fetchTrains(),
    ]).then(([gwResult, agentResult, yalaResult, trainResult]) => {
      if (cancelled) {
        return;
      }
      setGatewayOnline(gwResult.status === "fulfilled");
      setAgentsHealth(agentResult.status === "fulfilled" ? agentResult.value : null);
      setBlocks(yalaResult.status === "fulfilled" ? yalaResult.value : null);
      setTrains(trainResult.status === "fulfilled" ? trainResult.value : null);
    });

    return () => {
      cancelled = true;
    };
  }, []);

  const isMeshLive = gatewayOnline === true || Boolean(agentsHealth);
  const visibleBlocks = blocks && blocks.length > 0 ? blocks : PREVIEW_BLOCKS;
  const isShowingPreview = blocks === null;
  const seatsAvailable =
    trains !== null ? trains.reduce((total, train) => total + train.available_seats, 0) : 42;
  const modelLabel = agentsHealth?.llm_model ?? "Gemini / Gemma";

  return (
    <aside
      aria-label="Live Sovereign Mesh telemetry"
      className="rounded-3xl border border-border bg-glass-surface p-6 shadow-sm backdrop-blur-xl"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-4">
        <div className="flex items-center gap-2">
          <Server aria-hidden="true" className="h-4 w-4 text-accent" />
          <span className="font-mono text-xs font-semibold uppercase tracking-wider text-foreground">
            Sovereign Mesh
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge tone={isMeshLive ? "success" : "neutral"} dot>
            {isMeshLive ? "Live" : "Standby"}
          </StatusBadge>
          <span className="rounded-full border border-border bg-surface-elevated px-2.5 py-0.5 font-mono text-[11px] text-foreground">
            {modelLabel}
          </span>
        </div>
      </div>

      <div className="mt-5 flex items-center gap-4 rounded-2xl border border-border bg-background/80 p-4">
        <SovereignOrb
          size="md"
          active={isMeshLive}
          ariaLabel="CeylonGate Sovereign Mesh status indicator"
        />
        <div className="min-w-0 flex-1 space-y-2">
          <p className="text-xs font-medium text-foreground">Verified Protocol Channels</p>
          <ul className="space-y-1.5 font-mono text-[11px]">
            <li className="flex items-center justify-between gap-2 text-muted-foreground">
              <span className="inline-flex items-center gap-1.5 truncate">
                <Globe aria-hidden="true" className="h-3 w-3 shrink-0 text-accent-secondary" />
                Public MCP /mcp/public
              </span>
              <span className={gatewayOnline ? "text-success" : "text-muted-foreground"}>
                {gatewayOnline ? "Ready" : "Standby"}
              </span>
            </li>
            <li className="flex items-center justify-between gap-2 text-muted-foreground">
              <span className="inline-flex items-center gap-1.5 truncate">
                <Lock aria-hidden="true" className="h-3 w-3 shrink-0 text-accent" />
                Internal MCP /mcp/internal
              </span>
              <span className={gatewayOnline ? "text-success" : "text-muted-foreground"}>
                {gatewayOnline ? "Gated" : "Standby"}
              </span>
            </li>
            <li className="flex items-center justify-between gap-2 text-muted-foreground">
              <span className="inline-flex items-center gap-1.5 truncate">
                <Server aria-hidden="true" className="h-3 w-3 shrink-0 text-accent" />
                Immigration A2A /a2a/immigration
              </span>
              <span className={agentsHealth ? "text-success" : "text-muted-foreground"}>
                {agentsHealth ? "Online" : "Standby"}
              </span>
            </li>
          </ul>
        </div>
      </div>

      <div className="mt-4 space-y-3 rounded-2xl border border-border bg-background/80 p-4">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-medium text-foreground">
            <Trees aria-hidden="true" className="h-3.5 w-3.5 text-accent-secondary" />
            <span>Yala Wildlife Zones</span>
          </div>
          {isShowingPreview && (
            <span className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
              Demo Preview
            </span>
          )}
        </div>

        <div className="grid grid-cols-3 gap-2">
          {visibleBlocks.slice(0, 3).map((block) => (
            <div
              key={block.block_code}
              className="rounded-xl border border-border bg-surface px-2.5 py-2"
            >
              <p className="font-mono text-[11px] font-semibold text-foreground">
                {block.block_code}
              </p>
              <p
                className={
                  block.status === "OPEN"
                    ? "mt-0.5 font-mono text-[10px] font-medium text-success"
                    : "mt-0.5 font-mono text-[10px] font-medium text-destructive"
                }
              >
                {block.status}
              </p>
            </div>
          ))}
        </div>

        <div className="flex items-center justify-between gap-2 border-t border-border pt-3 text-xs">
          <span className="inline-flex items-center gap-1.5 text-muted-foreground">
            <TrainFront aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
            Kandy-Ella Seats Available
          </span>
          <span className="font-mono font-semibold tabular-nums text-foreground">
            {seatsAvailable} seats
          </span>
        </div>
      </div>
    </aside>
  );
}
