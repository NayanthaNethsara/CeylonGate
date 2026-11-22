"use client";

import { useEffect, useState } from "react";
import {
  AuditLogEntry,
  fetchAuditLogs,
  fetchGovernanceMetrics,
  GovernanceMetrics,
} from "@/lib/api";

interface OversightPanelProps {
  token: string | null;
}

export function OversightPanel({ token }: OversightPanelProps) {
  const [metrics, setMetrics] = useState<GovernanceMetrics | null>(null);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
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

  const activeMetrics = token ? metrics : null;
  const activeLogs = token ? logs : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 id="audit-table-heading" className="text-lg font-semibold text-foreground">
            PDPA Audit Trail & LKR Revenue Metering
          </h2>
          <p className="text-sm text-muted-foreground">
            Requires an authenticated internal token with the gov:read_audit scope.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refreshAudit()}
          disabled={!token || isLoading}
          className="rounded border border-border bg-surface px-3 py-1.5 text-sm font-medium text-foreground disabled:opacity-50"
        >
          {isLoading ? "Refreshing..." : "Refresh Audit"}
        </button>
      </div>

      {!token && (
        <p className="rounded border border-border bg-surface p-4 text-sm text-muted-foreground">
          Sign in with WSO2 (or paste an internal token) to load live PDPA audit logs and revenue.
        </p>
      )}

      {error && (
        <p className="rounded border border-destructive p-3 text-sm text-destructive">
          Error: {error}
        </p>
      )}

      {activeMetrics && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs text-muted-foreground">Total Calls</p>
            <p className="mt-1 font-mono text-2xl font-semibold text-foreground">
              {activeMetrics.total_calls}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs text-muted-foreground">Commercial B2B Calls</p>
            <p className="mt-1 font-mono text-2xl font-semibold text-foreground">
              {activeMetrics.commercial_calls}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs text-muted-foreground">Free Citizen / Gov Calls</p>
            <p className="mt-1 font-mono text-2xl font-semibold text-foreground">
              {activeMetrics.free_calls}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs text-muted-foreground">Denied Calls</p>
            <p className="mt-1 font-mono text-2xl font-semibold text-destructive">
              {activeMetrics.denied_calls}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-surface p-4">
            <p className="text-xs text-muted-foreground">Total Revenue (LKR)</p>
            <p className="mt-1 font-mono text-2xl font-semibold text-success">
              LKR {activeMetrics.total_revenue_lkr}
            </p>
          </div>
        </div>
      )}

      <div
        tabIndex={0}
        role="region"
        aria-labelledby="audit-table-heading"
        className="table-wrapper rounded-lg border border-border bg-surface"
      >
        <table className="w-full border-collapse text-left text-sm">
          <caption className="sr-only">Immutable PDPA audit logs and metered fees</caption>
          <thead>
            <tr className="border-b border-border text-xs uppercase text-muted-foreground">
              <th scope="col" className="px-3 py-2.5">
                Action
              </th>
              <th scope="col" className="px-3 py-2.5">
                Subject (sub)
              </th>
              <th scope="col" className="px-3 py-2.5">
                Agent (act.sub)
              </th>
              <th scope="col" className="px-3 py-2.5">
                Resource
              </th>
              <th scope="col" className="px-3 py-2.5">
                Scope
              </th>
              <th scope="col" className="px-3 py-2.5">
                Fee
              </th>
              <th scope="col" className="px-3 py-2.5">
                Status
              </th>
              <th scope="col" className="px-3 py-2.5">
                Timestamp
              </th>
            </tr>
          </thead>
          <tbody>
            {activeLogs.map((entry) => (
              <tr key={entry.id} className="border-b border-border bg-background last:border-b-0">
                <th scope="row" className="px-3 py-2.5 font-mono text-xs text-foreground">
                  {entry.action}
                </th>
                <td className="px-3 py-2.5 font-mono text-xs text-foreground">{entry.subject}</td>
                <td className="px-3 py-2.5 font-mono text-xs text-muted-foreground">
                  {entry.actor_agent_id ?? "-"}
                </td>
                <td className="px-3 py-2.5 font-mono text-xs text-muted-foreground">
                  {entry.resource}
                </td>
                <td className="px-3 py-2.5 font-mono text-xs text-muted-foreground">
                  {entry.scope_used}
                </td>
                <td className="px-3 py-2.5 font-mono text-xs text-foreground">
                  LKR {entry.fee_lkr}
                </td>
                <td className="px-3 py-2.5">
                  <span
                    className={
                      entry.status === "ALLOWED"
                        ? "font-mono text-xs font-semibold text-success"
                        : "font-mono text-xs font-semibold text-destructive"
                    }
                  >
                    {entry.status}
                  </span>
                </td>
                <td className="px-3 py-2.5 font-mono text-xs text-muted-foreground">
                  {new Date(entry.timestamp).toLocaleString()}
                </td>
              </tr>
            ))}
            {activeLogs.length === 0 && (
              <tr>
                <td
                  colSpan={8}
                  className="bg-background px-3 py-6 text-center text-muted-foreground"
                >
                  {token ? "No audit logs recorded yet." : "Authenticate to view audit records."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
