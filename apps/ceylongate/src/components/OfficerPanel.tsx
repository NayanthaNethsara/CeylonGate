"use client";

import { FormEvent, KeyboardEvent, useEffect, useState } from "react";
import {
  CheckCircle2,
  Loader2,
  RefreshCw,
  Send,
  ShieldAlert,
  Terminal,
  TrainFront,
  Trees,
} from "lucide-react";
import { FormattedText } from "@/components/FormattedText";
import { ProtocolTrace } from "@/components/ProtocolTrace";
import { AlertBanner, MetricCard, StatusBadge } from "@/components/ui";
import {
  fetchTrains,
  fetchYalaBlocks,
  type ParkBlock,
  type ProtocolTraceItem,
  publishOfficerUpdate,
  type TrainSchedule,
} from "@/lib/api";

interface OfficerPanelProps {
  token: string | null;
}

const DIRECTIVE_PRESETS = [
  {
    label: "Flood Closure: Yala-1",
    prompt: "Close Yala Block 1 for 3 days due to flooding",
  },
  {
    label: "Reopen Yala-1",
    prompt: "Reopen Yala Block 1 immediately",
  },
] as const;

export function OfficerPanel({ token }: OfficerPanelProps) {
  const [message, setMessage] = useState("Close Yala Block 1 for 3 days due to flooding");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [reply, setReply] = useState<string | null>(null);
  const [replyTrace, setReplyTrace] = useState<ProtocolTraceItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [blocks, setBlocks] = useState<ParkBlock[]>([]);
  const [trains, setTrains] = useState<TrainSchedule[]>([]);
  const [isLoadingBlocks, setIsLoadingBlocks] = useState(true);
  const [isAutoRefresh, setIsAutoRefresh] = useState(false);

  async function refreshState() {
    setIsLoadingBlocks(true);
    try {
      const [blockData, trainData] = await Promise.all([fetchYalaBlocks(), fetchTrains()]);
      setBlocks(blockData);
      setTrains(trainData);
      setError(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load ministry state");
    } finally {
      setIsLoadingBlocks(false);
    }
  }

  useEffect(() => {
    let cancelled = false;
    Promise.all([fetchYalaBlocks(), fetchTrains()])
      .then(([blockData, trainData]) => {
        if (!cancelled) {
          setBlocks(blockData);
          setTrains(trainData);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load ministry state");
        }
      })
      .finally(() => {
        if (!cancelled) {
          setIsLoadingBlocks(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!isAutoRefresh) {
      return;
    }
    let cancelled = false;
    const intervalId = window.setInterval(() => {
      Promise.all([fetchYalaBlocks(), fetchTrains()])
        .then(([blockData, trainData]) => {
          if (!cancelled) {
            setBlocks(blockData);
            setTrains(trainData);
            setError(null);
          }
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            setError(err instanceof Error ? err.message : "Failed to load ministry state");
          }
        });
    }, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [isAutoRefresh]);

  async function submitDirective() {
    if (!token) {
      setError("Sign in with WSO2 (or paste an officer token) before publishing.");
      return;
    }
    if (!message.trim()) {
      return;
    }
    setError(null);
    setReply(null);
    setReplyTrace([]);
    setIsSubmitting(true);
    try {
      const result = await publishOfficerUpdate(token, message, sessionId);
      setSessionId(result.session_id);
      setReply(result.reply || "Park state update processed.");
      setReplyTrace(result.tool_trace ?? []);
      await refreshState();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to publish update");
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitDirective();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isSubmitting && message.trim()) {
        void submitDirective();
      }
    }
  }

  const openCount = blocks.filter((block) => block.status === "OPEN").length;
  const closedCount = blocks.length - openCount;
  const availableSeatsTotal = trains.reduce((sum, item) => sum + item.available_seats, 0);

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <MetricCard label="Open Yala Blocks" value={openCount} icon={Trees} tone="success" />
        <MetricCard
          label="Closed Yala Blocks"
          value={closedCount}
          icon={ShieldAlert}
          tone={closedCount > 0 ? "destructive" : "neutral"}
        />
        <MetricCard
          label="Kandy-Ella Rail Seats"
          value={availableSeatsTotal}
          icon={TrainFront}
          tone="accent"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-12">
        <section className="rounded-2xl border border-border bg-surface p-6 shadow-xs lg:col-span-5">
          <div className="flex items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold text-foreground">Operational Command</h3>
              <p className="mt-1 text-sm text-muted-foreground">
                Issue plain-language directives to update wildlife park zones via internal MCP.
              </p>
            </div>
            <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
              <Terminal aria-hidden="true" className="h-4 w-4" />
            </span>
          </div>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div className="rounded-2xl border border-border bg-background p-4 shadow-2xs transition-colors focus-within:border-accent">
              <label
                htmlFor="officer-message"
                className="block font-mono text-[11px] font-medium uppercase tracking-wider text-muted-foreground"
              >
                Directive Prompt
              </label>
              <textarea
                id="officer-message"
                rows={3}
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                onKeyDown={handleKeyDown}
                className="mt-2 w-full bg-transparent text-sm leading-relaxed text-foreground placeholder:text-muted-foreground focus:outline-none"
                placeholder="Close Yala Block 1 for 3 days due to flooding"
                required
              />

              <div className="mt-3 flex flex-wrap gap-2 border-t border-border pt-3">
                {DIRECTIVE_PRESETS.map((preset) => (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() => setMessage(preset.prompt)}
                    className="rounded-full border border-border bg-surface px-3 py-1 text-xs font-medium text-foreground transition-colors hover:border-border-strong hover:bg-surface-elevated"
                  >
                    {preset.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <StatusBadge tone={token ? "success" : "neutral"} dot>
                {token ? "Officer token ready" : "Sign in to publish"}
              </StatusBadge>
              <button
                type="submit"
                disabled={isSubmitting || !message.trim()}
                className="inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2 text-sm font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-50"
              >
                {isSubmitting ? (
                  <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
                ) : (
                  <Send aria-hidden="true" className="h-4 w-4" />
                )}
                {isSubmitting ? "Publishing..." : "Publish Live State"}
              </button>
            </div>
          </form>

          {error && (
            <div className="mt-4">
              <AlertBanner tone="destructive">Error: {error}</AlertBanner>
            </div>
          )}

          {reply && (
            <div className="mt-4 rounded-xl border border-success/30 bg-success-soft p-4">
              <div className="mb-2 flex items-center gap-2">
                <CheckCircle2 aria-hidden="true" className="h-4 w-4 text-success" />
                <p className="font-mono text-xs font-semibold uppercase tracking-wide text-success">
                  Agent Confirmation
                </p>
              </div>
              <div className="text-foreground">
                <FormattedText text={reply} />
                <ProtocolTrace steps={replyTrace} />
              </div>
            </div>
          )}
        </section>

        <div className="space-y-6 lg:col-span-7">
          <section className="space-y-5 rounded-2xl border border-border bg-surface p-6 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 id="yala-status-heading" className="text-base font-semibold text-foreground">
                  Live Yala Park Status
                </h3>
                <p className="text-xs text-muted-foreground">
                  Real-time wildlife zone inventory exposed via public MCP resource
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  aria-pressed={isAutoRefresh}
                  onClick={() => setIsAutoRefresh((prev) => !prev)}
                  className={
                    isAutoRefresh
                      ? "inline-flex items-center gap-1.5 rounded-lg border border-accent/30 bg-accent-soft px-3 py-1.5 text-xs font-medium text-accent"
                      : "inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground"
                  }
                >
                  <span
                    aria-hidden="true"
                    className={`h-1.5 w-1.5 rounded-full ${isAutoRefresh ? "animate-pulse bg-accent" : "bg-muted-foreground"}`}
                  />
                  Auto-Refresh 5s
                </button>

                <button
                  type="button"
                  onClick={() => void refreshState()}
                  disabled={isLoadingBlocks}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated disabled:opacity-50"
                >
                  <RefreshCw
                    aria-hidden="true"
                    className={`h-3.5 w-3.5 ${isLoadingBlocks ? "animate-spin" : ""}`}
                  />
                  {isLoadingBlocks ? "Refreshing..." : "Refresh"}
                </button>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              {blocks.map((block) => {
                const isOpen = block.status === "OPEN";
                return (
                  <div
                    key={block.block_code}
                    className="flex flex-col justify-between gap-3 rounded-xl border border-border bg-background p-4 transition-colors hover:border-border-strong"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-sm font-semibold text-foreground">
                        {block.block_code}
                      </span>
                      <StatusBadge tone={isOpen ? "success" : "destructive"} dot>
                        {block.status}
                      </StatusBadge>
                    </div>
                    <p className="line-clamp-2 text-xs text-muted-foreground">
                      {block.reason ?? "Normal wildlife safari operations"}
                    </p>
                    <button
                      type="button"
                      onClick={() =>
                        setMessage(
                          isOpen
                            ? `Close ${block.block_code} for 3 days due to flooding`
                            : `Reopen ${block.block_code} immediately`,
                        )
                      }
                      className="self-start rounded-lg border border-border bg-surface px-2.5 py-1 text-[11px] font-medium text-foreground transition-colors hover:bg-surface-elevated"
                    >
                      {isOpen ? "Draft Closure" : "Draft Reopen"}
                    </button>
                  </div>
                );
              })}
            </div>

            <div
              tabIndex={0}
              role="region"
              aria-labelledby="yala-status-heading"
              className="table-wrapper rounded-xl border border-border bg-background"
            >
              <table className="w-full border-collapse text-left text-sm">
                <caption className="sr-only">Live operational status of Yala park blocks</caption>
                <thead>
                  <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                    <th scope="col" className="px-4 py-3 font-medium">
                      Block
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Reason
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Updated By
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {blocks.map((block) => (
                    <tr
                      key={block.block_code}
                      className="border-b border-border transition-colors last:border-b-0 hover:bg-surface-elevated/60"
                    >
                      <th
                        scope="row"
                        className="px-4 py-3 font-mono text-xs font-semibold text-foreground"
                      >
                        {block.block_code}
                      </th>
                      <td className="px-4 py-3">
                        <StatusBadge tone={block.status === "OPEN" ? "success" : "destructive"} dot>
                          {block.status}
                        </StatusBadge>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground">{block.reason ?? "-"}</td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {block.updated_by}
                      </td>
                    </tr>
                  ))}
                  {blocks.length === 0 && !isLoadingBlocks && (
                    <tr>
                      <td colSpan={4} className="px-4 py-8 text-center text-muted-foreground">
                        No park blocks found. Ensure gov-mcp-gateway is running.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section className="space-y-4 rounded-2xl border border-border bg-surface p-6 shadow-xs">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h3
                  id="train-inventory-heading"
                  className="text-base font-semibold text-foreground"
                >
                  Live Kandy-Ella Railway Inventory
                </h3>
                <p className="text-xs text-muted-foreground">
                  Seat availability decrements automatically when partners book via MCP
                </p>
              </div>
              <StatusBadge tone="accent">{trains.length} Trains</StatusBadge>
            </div>

            <div
              tabIndex={0}
              role="region"
              aria-labelledby="train-inventory-heading"
              className="table-wrapper rounded-xl border border-border bg-background"
            >
              <table className="w-full border-collapse text-left text-sm">
                <caption className="sr-only">Live Sri Lanka Railways seat inventory</caption>
                <thead>
                  <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                    <th scope="col" className="px-4 py-3 font-medium">
                      Train
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Route
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Schedule
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Seats Left
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Fare
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {trains.map((train) => (
                    <tr
                      key={train.train_code}
                      className="border-b border-border transition-colors last:border-b-0 hover:bg-surface-elevated/60"
                    >
                      <th scope="row" className="px-4 py-3">
                        <p className="font-mono text-xs font-semibold text-foreground">
                          {train.train_code}
                        </p>
                        <p className="text-xs font-normal text-muted-foreground">
                          {train.train_name}
                        </p>
                      </th>
                      <td className="px-4 py-3 text-xs text-foreground">
                        {train.origin} - {train.destination}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs tabular-nums text-muted-foreground">
                        {train.departure_time} - {train.arrival_time}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge
                          tone={train.available_seats > 5 ? "success" : "destructive"}
                          dot
                        >
                          {train.available_seats} seats
                        </StatusBadge>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs font-medium tabular-nums text-foreground">
                        LKR {train.fare_lkr}
                      </td>
                    </tr>
                  ))}
                  {trains.length === 0 && !isLoadingBlocks && (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-muted-foreground">
                        No railway schedules loaded.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
