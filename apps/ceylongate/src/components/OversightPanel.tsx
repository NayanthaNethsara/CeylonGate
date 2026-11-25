"use client";

import { useEffect, useState } from "react";
import {
  Activity,
  Banknote,
  Building2,
  Download,
  Lock,
  RefreshCw,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Users,
} from "lucide-react";
import { AlertBanner, MetricCard, StatusBadge } from "@/components/ui";
import {
  AGENTS_GOV_URL,
  ApiError,
  type AuditLogEntry,
  fetchAuditLogs,
  fetchGovernanceMetrics,
  fetchIssuedRecords,
  fetchServiceHealth,
  GATEWAY_URL,
  type GovernanceMetrics,
  type IssuedRecordsResponse,
  type ServiceHealth,
} from "@/lib/api";

interface OversightPanelProps {
  token: string | null;
  onSignIn: () => void;
  onSessionExpired: () => void;
}

type StatusFilter = "ALL" | "ALLOWED" | "DENIED";
type OversightView = "audit" | "records";

function escapeCsvCell(rawValue: unknown): string {
  const text = String(rawValue ?? "");
  const neutralized = /^[=+\-@\t\r]/.test(text) ? `'${text}` : text;
  return `"${neutralized.replace(/"/g, '""')}"`;
}

export function OversightPanel({ token, onSignIn, onSessionExpired }: OversightPanelProps) {
  const [metrics, setMetrics] = useState<GovernanceMetrics | null>(null);
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [records, setRecords] = useState<IssuedRecordsResponse | null>(null);
  const [view, setView] = useState<OversightView>("audit");
  const [filter, setFilter] = useState<StatusFilter>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [isAutoRefresh, setIsAutoRefresh] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [gatewayOnline, setGatewayOnline] = useState<boolean | null>(null);
  const [agentsHealth, setAgentsHealth] = useState<ServiceHealth | null>(null);
  const [agentsOffline, setAgentsOffline] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchServiceHealth(GATEWAY_URL)
      .then(() => {
        if (!cancelled) {
          setGatewayOnline(true);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setGatewayOnline(false);
        }
      });

    fetchServiceHealth(AGENTS_GOV_URL)
      .then((health) => {
        if (!cancelled) {
          setAgentsHealth(health);
          setAgentsOffline(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setAgentsOffline(true);
        }
      });

    return () => {
      cancelled = true;
    };
  }, []);

  async function refreshAudit() {
    if (!token) {
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const [metricsData, auditData, recordsData] = await Promise.all([
        fetchGovernanceMetrics(token),
        fetchAuditLogs(token, 50),
        fetchIssuedRecords(token, 25),
      ]);
      setMetrics(metricsData);
      setLogs(auditData);
      setRecords(recordsData);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          onSessionExpired();
          return;
        }
        if (err.status === 403) {
          setError("Your account does not have Oversight audit permissions.");
          return;
        }
      }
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
    Promise.all([
      fetchGovernanceMetrics(token),
      fetchAuditLogs(token, 50),
      fetchIssuedRecords(token, 25),
    ])
      .then(([metricsData, auditData, recordsData]) => {
        if (!cancelled) {
          setMetrics(metricsData);
          setLogs(auditData);
          setRecords(recordsData);
          setError(null);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          if (err instanceof ApiError && err.status === 401) {
            onSessionExpired();
            return;
          }
          if (err instanceof ApiError && err.status === 403) {
            setError("Your account does not have Oversight audit permissions.");
            return;
          }
          setError(err instanceof Error ? err.message : "Failed to load oversight metrics");
        }
      });
    return () => {
      cancelled = true;
    };
  }, [onSessionExpired, token]);

  useEffect(() => {
    if (!isAutoRefresh || !token) {
      return;
    }
    let cancelled = false;
    const intervalId = window.setInterval(() => {
      Promise.all([
        fetchGovernanceMetrics(token),
        fetchAuditLogs(token, 50),
        fetchIssuedRecords(token, 25),
      ])
        .then(([metricsData, auditData, recordsData]) => {
          if (!cancelled) {
            setMetrics(metricsData);
            setLogs(auditData);
            setRecords(recordsData);
            setError(null);
          }
        })
        .catch((err: unknown) => {
          if (!cancelled) {
            if (err instanceof ApiError && err.status === 401) {
              onSessionExpired();
              return;
            }
            if (err instanceof ApiError && err.status === 403) {
              setError("Your account does not have Oversight audit permissions.");
              return;
            }
            setError(err instanceof Error ? err.message : "Failed to load oversight metrics");
          }
        });
    }, 5000);
    return () => {
      cancelled = true;
      window.clearInterval(intervalId);
    };
  }, [isAutoRefresh, onSessionExpired, token]);

  const activeMetrics = token ? metrics : null;
  const activeLogs = token ? logs : [];
  const activeRecords = token ? records : null;

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredLogs = activeLogs.filter((entry) => {
    if (filter !== "ALL" && entry.status !== filter) {
      return false;
    }
    if (!normalizedQuery) {
      return true;
    }
    const fields = [
      entry.action,
      entry.subject,
      entry.actor_agent_id ?? "",
      entry.resource,
      entry.scope_used,
      entry.detail ?? "",
    ];
    return fields.some((field) => field.toLowerCase().includes(normalizedQuery));
  });

  function handleExportCsv() {
    if (filteredLogs.length === 0) {
      return;
    }
    const headers = [
      "id",
      "timestamp",
      "subject",
      "actor_agent_id",
      "actor_type",
      "client_id",
      "action",
      "resource",
      "scope_used",
      "fee_lkr",
      "status",
      "detail",
    ];
    const rows = filteredLogs.map((entry) =>
      [
        entry.id,
        entry.timestamp,
        entry.subject,
        entry.actor_agent_id ?? "",
        entry.actor_type,
        entry.client_id ?? "",
        entry.action,
        entry.resource,
        entry.scope_used,
        entry.fee_lkr,
        entry.status,
        entry.detail ?? "",
      ]
        .map(escapeCsvCell)
        .join(","),
    );
    const csvContent = [headers.join(","), ...rows].join("\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `ceylongate-pdpa-audit-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3
            id="audit-table-heading"
            className="text-base font-semibold tracking-tight text-foreground"
          >
            PDPA Audit Trail & LKR Revenue Metering
          </h3>
          <p className="text-sm text-muted-foreground">
            Live PDPA compliance ledger, issued permits, railway bookings, and commercial revenue.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-border bg-surface p-0.5">
            <button
              type="button"
              onClick={() => setView("audit")}
              className={
                view === "audit"
                  ? "rounded-md bg-accent px-3 py-1 text-xs font-medium text-accent-foreground"
                  : "rounded-md px-3 py-1 text-xs font-medium text-muted-foreground hover:text-foreground"
              }
            >
              Audit Ledger
            </button>
            <button
              type="button"
              onClick={() => setView("records")}
              className={
                view === "records"
                  ? "rounded-md bg-accent px-3 py-1 text-xs font-medium text-accent-foreground"
                  : "rounded-md px-3 py-1 text-xs font-medium text-muted-foreground hover:text-foreground"
              }
            >
              Issued Permits & Bookings
            </button>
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

          <button
            type="button"
            onClick={handleExportCsv}
            disabled={filteredLogs.length === 0}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3.5 py-1.5 text-xs font-medium text-foreground shadow-xs transition-colors hover:bg-surface-elevated disabled:opacity-50"
          >
            <Download aria-hidden="true" className="h-3.5 w-3.5" />
            Export CSV
          </button>
        </div>
      </div>

      {!token && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-surface p-5 shadow-xs">
          <div className="flex items-start gap-3">
            <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-accent/20 bg-accent-soft text-accent">
              <Lock aria-hidden="true" className="h-4 w-4" />
            </span>
            <div>
              <p className="text-sm font-semibold text-foreground">
                Oversight Authentication Required
              </p>
              <p className="mt-0.5 text-sm text-muted-foreground">
                Sign in with an authorized oversight account to inspect live PDPA audit logs, issued
                permits, and revenue metering.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onSignIn}
            className="inline-flex items-center gap-2 rounded-xl bg-accent px-4 py-2 text-xs font-medium text-accent-foreground shadow-xs transition-opacity hover:opacity-90"
          >
            <ShieldCheck aria-hidden="true" className="h-4 w-4" />
            Sign In to View Ledger
          </button>
        </div>
      )}

      {error && <AlertBanner tone="destructive">Error: {error}</AlertBanner>}

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-glass-surface px-4 py-2.5 text-xs backdrop-blur-sm">
        <div className="flex items-center gap-2 font-medium text-foreground">
          <Server aria-hidden="true" className="h-3.5 w-3.5 text-accent" />
          <span>System Status</span>
        </div>
        <div className="flex flex-wrap items-center gap-4 font-mono text-[11px] text-muted-foreground">
          <span>
            Gateway:{" "}
            <span
              className={
                gatewayOnline === true
                  ? "text-success"
                  : gatewayOnline === false
                    ? "text-destructive"
                    : undefined
              }
            >
              {gatewayOnline === true ? "Online" : gatewayOnline === false ? "Offline" : "Checking"}
            </span>
          </span>
          <span>
            Gov Agents:{" "}
            <span
              className={
                agentsHealth ? "text-success" : agentsOffline ? "text-destructive" : undefined
              }
            >
              {agentsHealth ? "Online" : agentsOffline ? "Offline" : "Checking"}
            </span>
          </span>
          {agentsHealth?.llm_model && (
            <span className="text-foreground">Model: {agentsHealth.llm_model}</span>
          )}
        </div>
      </div>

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

      {view === "audit" ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3">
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

            <div className="relative min-w-64 flex-1 sm:max-w-xs">
              <Search
                aria-hidden="true"
                className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="Filter action, sub, agent, or detail..."
                className="w-full rounded-lg border border-border bg-surface py-1.5 pl-8 pr-3 text-xs text-foreground placeholder:text-muted-foreground focus:border-accent focus:outline-none"
              />
            </div>
          </div>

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
                      User
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Partner Agent
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Resource
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Detail
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Fee
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Time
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
                        title={`Scope: ${entry.scope_used}`}
                        className="px-4 py-3 font-mono text-xs font-medium text-foreground"
                      >
                        {entry.action}
                      </th>
                      <td className="px-4 py-3 font-mono text-xs text-foreground">
                        {entry.subject}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {entry.actor_agent_id ?? "-"}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {entry.resource}
                      </td>
                      <td
                        title={entry.detail ?? undefined}
                        className="max-w-52 truncate px-4 py-3 font-mono text-xs text-muted-foreground"
                      >
                        {entry.detail ?? "-"}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs font-medium tabular-nums text-foreground">
                        LKR {entry.fee_lkr}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge
                          tone={entry.status === "ALLOWED" ? "success" : "destructive"}
                          dot
                        >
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
      ) : (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
            <div className="border-b border-border px-4 py-3">
              <h4 id="permits-table-heading" className="text-sm font-semibold text-foreground">
                Issued Wildlife Permits ({activeRecords?.permits.length ?? 0})
              </h4>
            </div>
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="permits-table-heading"
              className="table-wrapper"
            >
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                    <th scope="col" className="px-4 py-3 font-medium">
                      Permit
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Block / Date
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Visitor Hash
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Agent
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {(activeRecords?.permits ?? []).map((permit) => (
                    <tr
                      key={permit.permit_number}
                      className="border-b border-border bg-background last:border-b-0 hover:bg-surface-elevated/60"
                    >
                      <th
                        scope="row"
                        className="px-4 py-3 font-mono text-xs font-semibold text-success"
                      >
                        {permit.permit_number}
                      </th>
                      <td className="px-4 py-3 text-xs text-foreground">
                        <span className="font-mono font-medium">{permit.block_code}</span>
                        <span className="ml-2 text-muted-foreground">{permit.visit_date}</span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {permit.visitor_id_hash}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {permit.actor_agent_id ?? "-"}
                      </td>
                    </tr>
                  ))}
                  {(activeRecords?.permits.length ?? 0) === 0 && (
                    <tr>
                      <td
                        colSpan={4}
                        className="bg-background px-4 py-8 text-center text-muted-foreground"
                      >
                        No wildlife permits issued yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section className="overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
            <div className="border-b border-border px-4 py-3">
              <h4 id="bookings-table-heading" className="text-sm font-semibold text-foreground">
                Issued Railway Bookings ({activeRecords?.train_bookings.length ?? 0})
              </h4>
            </div>
            <div
              tabIndex={0}
              role="region"
              aria-labelledby="bookings-table-heading"
              className="table-wrapper"
            >
              <table className="w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-border text-xs uppercase tracking-wide text-muted-foreground">
                    <th scope="col" className="px-4 py-3 font-medium">
                      PNR
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Train / Seats
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Passenger Hash
                    </th>
                    <th scope="col" className="px-4 py-3 font-medium">
                      Fare
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {(activeRecords?.train_bookings ?? []).map((booking) => (
                    <tr
                      key={booking.pnr}
                      className="border-b border-border bg-background last:border-b-0 hover:bg-surface-elevated/60"
                    >
                      <th
                        scope="row"
                        className="px-4 py-3 font-mono text-xs font-semibold text-accent"
                      >
                        {booking.pnr}
                      </th>
                      <td className="px-4 py-3 text-xs text-foreground">
                        <span className="font-mono font-medium">{booking.train_code}</span>
                        <span className="ml-2 text-muted-foreground">x{booking.seat_count}</span>
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                        {booking.passenger_id_hash}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs tabular-nums text-foreground">
                        LKR {booking.total_fare_lkr}
                      </td>
                    </tr>
                  ))}
                  {(activeRecords?.train_bookings.length ?? 0) === 0 && (
                    <tr>
                      <td
                        colSpan={4}
                        className="bg-background px-4 py-8 text-center text-muted-foreground"
                      >
                        No railway bookings issued yet.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
