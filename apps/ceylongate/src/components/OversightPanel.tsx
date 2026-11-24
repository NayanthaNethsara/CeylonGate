"use client";

import { useEffect, useState } from "react";
import { Activity, Banknote, Building2, Lock, RefreshCw, ShieldAlert, Users } from "lucide-react";
import { AlertBanner, MetricCard, StatusBadge } from "@/components/ui";
import {
  AuditLogEntry,
  fetchAuditLogs,
  fetchGovernanceMetrics,
  GovernanceMetrics,
} from "@/lib/api";

interface OversightPanelProps {
  token: string | null;
}

type StatusFilter = "ALL" | "ALLOWED" | "DENIED";

export function OversightPanel({ token }: OversightPanelProps) {
  const [metrics, setMetrics] = useState<GovernanceMetrics | null>(null);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [filter, setFilter] = useState<StatusFilter>("ALL");
  const [isAutoRefresh, setIsAutoRefresh] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function refreshAudit() {
    if (!token) {
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const [metricsData, auditData] = await Promise.all([
        fetchGovernanceMetrics(token),
        fetchAuditLogs(token, 50),
      ]);
      setMetrics(metricsData);
      setLogs(auditData);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load oversight metrics");
    } finally {
      setIsLoading(false);
    }
  }

  useEffect(() => {
    if (!token) {
      return;
    }
    let cancelled = false;
    Promise.all([fetchGovernanceMetrics(token), fetchAuditLogs(token, 50)])
      .then(([metricsData, auditData]) => {
        if (!cancelled) {
          setMetrics(metricsData);
          setLogs(auditData);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load oversight metrics");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [token]);

  useEffect(() => {
    if (!isAutoRefresh || !token) {
      return;
    }
    let cancelled = false;
    const intervalId = window.setInterval(() => {
      Promise.all([fetchGovernanceMetrics(token), fetchAuditLogs(token, 50)])
        .then(([metricsData, auditData]) => {
          if (!cancelled) {
            setMetrics(metricsData);
            setLogs(auditData);
            setError(null);
          }
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            setError(err instanceof Error ? err.message : "Failed to load oversight metrics");
          }
        });
    }, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [isAutoRefresh, token]);

  const activeMetrics = token ? metrics : null;
  const activeLogs = token ? logs : [];
  const filteredLogs =
    filter === "ALL" ? activeLogs : activeLogs.filter((entry) => entry.status === filter);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 id="audit-table-heading" className="text-base font-semibold text-foreground">
            PDPA Audit Trail & LKR Revenue Metering
          </h3>
          <p className="text-sm text-muted-foreground">
            Requires an authenticated internal token with the gov:read_audit scope.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-border bg-surface p-0.5">
            {(["ALL", "ALLOWED", "DENIED"] as const).map((statusOption) => (
              <button
                key={statusOption}
                type="button"
                onClick={() => setFilter(statusOption)}
                className={
                  filter === statusOption
                    ? "rounded-md bg-accent px-2.5 py-1 font-mono text-xs font-medium text-accent-foreground"
                    : "rounded-md px-2.5 py-1 font-mono text-xs font-medium text-muted-foreground hover:text-foreground"
                }
              >
                {statusOption}
              </button>
            ))}
          </div>

          <button
            type="button"
            aria-pressed={isAutoRefresh}
            disabled={!token}
            onClick={() => setIsAutoRefresh((prev) => !prev)}
            className={
              isAutoRefresh
                ? "inline-flex items-center gap-1.5 rounded-lg border border-accent/30 bg-accent-soft px-3 py-1.5 text-xs font-medium text-accent disabled:opacity-50"
                : "inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:bg-surface-elevated hover:text-foreground disabled:opacity-50"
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
            onClick={() => void refreshAudit()}
            disabled={!token || isLoading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3.5 py-1.5 text-xs font-medium text-foreground shadow-xs transition-colors hover:bg-surface-elevated disabled:opacity-50"
          >
            <RefreshCw
              aria-hidden="true"
              className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`}
            />
            {isLoading ? "Refreshing..." : "Refresh Audit"}
          </button>
        </div>
      </div>

      {!token && (
        <div className="flex items-center gap-3 rounded-2xl border border-border bg-surface p-5 shadow-xs">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-border bg-surface-elevated text-muted-foreground">
            <Lock aria-hidden="true" className="h-4 w-4" />
          </span>
          <div>
            <p className="text-sm font-medium text-foreground">Authentication Required</p>
            <p className="text-sm text-muted-foreground">
              Sign in with WSO2 (or paste an internal token) to load live PDPA audit logs and
              revenue metering.
            </p>
          </div>
        </div>
      )}

      {error && <AlertBanner tone="destructive">Error: {error}</AlertBanner>}

      {activeMetrics && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <MetricCard
            label="Total Calls"
            value={activeMetrics.total_calls}
            icon={Activity}
            tone="neutral"
          />
          <MetricCard
            label="Commercial B2B"
            value={activeMetrics.commercial_calls}
            icon={Building2}
            tone="accent"
          />
          <MetricCard
            label="Free Citizen / Gov"
            value={activeMetrics.free_calls}
            icon={Users}
            tone="neutral"
          />
          <MetricCard
            label="Denied Calls"
            value={activeMetrics.denied_calls}
            icon={ShieldAlert}
            tone="destructive"
          />
          <MetricCard
            label="Total Revenue"
            value={`LKR ${activeMetrics.total_revenue_lkr}`}
            icon={Banknote}
            tone="success"
          />
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
        <div
          tabIndex={0}
          role="region"
          aria-labelledby="audit-table-heading"
          className="table-wrapper"
        >
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Immutable PDPA audit logs and metered fees</caption>
            <thead>
              <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                <th scope="col" className="px-4 py-3 font-medium">
                  Action
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Subject (sub)
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Agent (act.sub)
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Resource
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Scope
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Fee
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Status
                </th>
                <th scope="col" className="px-4 py-3 font-medium">
                  Timestamp
                </th>
              </tr>
            </thead>
            <tbody>
              {filteredLogs.map((entry) => (
                <tr
                  key={entry.id}
                  className="border-b border-border bg-background transition-colors last:border-b-0 hover:bg-surface-elevated/60"
                >
                  <th
                    scope="row"
                    className="px-4 py-3 font-mono text-xs font-medium text-foreground"
                  >
                    {entry.action}
                  </th>
                  <td className="px-4 py-3 font-mono text-xs text-foreground">{entry.subject}</td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {entry.actor_agent_id ?? "-"}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {entry.resource}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                    {entry.scope_used}
                  </td>
                  <td className="px-4 py-3 font-mono text-xs font-medium tabular-nums text-foreground">
                    LKR {entry.fee_lkr}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge tone={entry.status === "ALLOWED" ? "success" : "destructive"} dot>
                      {entry.status}
                    </StatusBadge>
                  </td>
                  <td className="px-4 py-3 font-mono text-xs tabular-nums text-muted-foreground">
                    {new Date(entry.timestamp).toLocaleString()}
                  </td>
                </tr>
              ))}
              {filteredLogs.length === 0 && (
                <tr>
                  <td
                    colSpan={8}
                    className="bg-background px-4 py-8 text-center text-muted-foreground"
                  >
                    {token
                      ? "No matching audit logs recorded yet."
                      : "Authenticate to view audit records."}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
