import { useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatColomboDate, formatColomboTime } from "@/lib/format";
import {
  useAudit,
  useAuditorMetrics,
  useAuditTrace,
  useConsentLog,
  useExportAuditBundle,
  useLiveTasks,
  useOverrides,
  useRecords,
  useRefusals,
  useVerify,
} from "@/lib/queries";
import { AdminPortal } from "@/views/admin/admin-portal";

const periods = [
  { value: "today", label: "Today" },
  { value: "week", label: "7 days" },
  { value: "month", label: "Month" },
];

const trafficConfig = {
  partner: { label: "Partners (paid)", color: "var(--chart-1)" },
  citizen: { label: "Citizens (free)", color: "var(--chart-2)" },
} satisfies ChartConfig;

export function OversightPage() {
  const [todayLabel] = useState(() => formatColomboDate(new Date().toISOString()));
  const [period, setPeriod] = useState("today");
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const metrics = useAuditorMetrics(period);
  const audit = useAudit();
  const refusals = useRefusals();
  const verify = useVerify();
  const auditTrace = useAuditTrace(selectedTraceId);
  const exportBundle = useExportAuditBundle();
  const consents = useConsentLog();
  const overrides = useOverrides();
  const liveTasks = useLiveTasks();
  const records = useRecords();

  function handleExportBundle() {
    exportBundle.mutate(undefined, {
      onSuccess: (payload) => {
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `ceylongate-audit-bundle-${new Date().toISOString().slice(0, 10)}.json`;
        link.click();
        URL.revokeObjectURL(url);
      },
    });
  }

  const m = metrics.data;
  const overrideRate =
    m && m.cases.officer_decisions > 0
      ? `${Math.round((m.cases.overrides / m.cases.officer_decisions) * 100)}%`
      : "0%";

  const hourlyData = (m?.traffic_by_hour ?? []).map((entry) => ({
    hour: String(entry.hour).padStart(2, "0"),
    partner: entry.partner,
    citizen: entry.citizen,
  }));

  const serviceRevenue = Object.entries(m?.revenue_by_service ?? {}).map(([service, amount]) => ({
    label: service,
    value: `LKR ${amount.toLocaleString()}`,
  }));

  return (
    <AdminPortal live>
      <PageHeader
        eyebrow={`Oversight · ${todayLabel}`}
        title="Who used government services, and on what terms"
        action={
          <ChoiceToggle label="Period" choices={periods} value={period} onChange={setPeriod} />
        }
      />

      <StatRow
        stats={[
          {
            value: `LKR ${(m?.revenue_lkr ?? 0).toLocaleString()}`,
            label: "State revenue from partner fees",
            tone: "primary",
          },
          {
            value: (m?.partner_calls ?? 0).toLocaleString(),
            label: "Partner calls",
          },
          {
            value: (m?.citizen_requests ?? 0).toLocaleString(),
            label: "Citizen requests, free",
          },
          { value: String(m?.cases.awaiting_officer ?? 0), label: "Cases waiting for officers" },
          { value: overrideRate, label: "Officer overrides of AI advice" },
        ]}
      />

      <SectionCard title="Requests by hour" description="Asia/Colombo">
        {hourlyData.length > 0 ? (
          <ChartContainer config={trafficConfig} className="aspect-auto h-60 w-full">
            <BarChart data={hourlyData} margin={{ top: 8, right: 8, left: 8 }}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="hour" tickLine={false} axisLine={false} />
              <ChartTooltip content={<ChartTooltipContent />} />
              <ChartLegend content={<ChartLegendContent />} />
              <Bar dataKey="partner" fill="var(--color-partner)" isAnimationActive={false} />
              <Bar dataKey="citizen" fill="var(--color-citizen)" isAnimationActive={false} />
            </BarChart>
          </ChartContainer>
        ) : (
          <Note>{metrics.isPending ? "Loading hourly metrics…" : "Metrics unavailable."}</Note>
        )}
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <SectionCard
          title="Revenue by service"
          description="Citizen requests are recorded at LKR 0"
        >
          {serviceRevenue.length > 0 ? (
            <KeyValueList items={serviceRevenue} />
          ) : (
            <Note>No metered partner revenue in this period yet.</Note>
          )}
        </SectionCard>

        <Card id="ai">
          <CardHeader>
            <CardTitle>Officer decisions vs AI advice</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <KeyValueList
              items={[
                {
                  label: "Agreed with advice",
                  value: String((m?.cases.officer_decisions ?? 0) - (m?.cases.overrides ?? 0)),
                },
                {
                  label: "Overrode advice",
                  value: String(m?.cases.overrides ?? 0),
                  tone: (m?.cases.overrides ?? 0) > 0 ? "problem" : "default",
                },
                {
                  label: "Approved by policy, no officer",
                  value: String(m?.cases.auto_approved_today ?? 0),
                },
              ]}
            />
            {(overrides.data?.length ?? 0) > 0 && (
              <ItemGroup className="gap-2">
                {overrides.data?.map((item) => (
                  <Item key={item.id} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>
                        {item.id} · {item.partner_name}
                      </ItemTitle>
                      <ItemDescription>
                        AI advised {item.recommendation ?? "review"} · {item.state}
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                ))}
              </ItemGroup>
            )}
          </CardContent>
        </Card>

        <Card id="audit">
          <CardHeader>
            <CardTitle>Audit chain</CardTitle>
            <CardDescription>{verify.data?.entries ?? 0} entries</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {verify.data ? (
              <>
                <span
                  className={
                    verify.data.ok
                      ? "text-base font-semibold text-primary"
                      : "text-base font-semibold text-destructive"
                  }
                >
                  {verify.data.ok
                    ? "Verified, no breaks"
                    : `Chain broken at seq ${verify.data.first_broken_seq}`}
                </span>
                <KeyValueList
                  items={[
                    {
                      label: "Latest entry hash",
                      value: `${verify.data.last_hash.slice(0, 12)}…`,
                      mono: true,
                    },
                  ]}
                />
              </>
            ) : (
              <Note>
                {verify.isPending ? "Verifying hash chain…" : "Verification unavailable."}
              </Note>
            )}
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={verify.isFetching}
              onClick={() => void verify.refetch()}
            >
              {verify.isFetching ? "Verifying…" : "Verify again"}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={exportBundle.isPending}
              onClick={handleExportBundle}
            >
              {exportBundle.isPending ? "Exporting…" : "Export signed bundle"}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title="Delegated tasks now (A2A)">
        {(liveTasks.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {liveTasks.data?.map((task) => (
              <Item key={task.id} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {task.id} · {task.skill}
                  </ItemTitle>
                  <ItemDescription>
                    {task.partner_name} · {task.state} · {task.travellers} travellers
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Badge variant="outline">{task.state}</Badge>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>No open delegated tasks right now.</Note>
        )}
      </SectionCard>

      <Card id="consents">
        <CardHeader>
          <CardTitle>Consent log</CardTitle>
          <CardDescription>
            Who allowed what. People are shown as hashed references.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {(consents.data?.length ?? 0) > 0 ? (
            <Table className="min-w-170">
              <TableHeader>
                <TableRow>
                  <TableHead>Time</TableHead>
                  <TableHead>Person (hashed)</TableHead>
                  <TableHead>Partner</TableHead>
                  <TableHead>Allowed</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {consents.data?.map((consent) => (
                  <TableRow key={consent.id}>
                    <TableCell className="tabular-nums">
                      {formatColomboTime(consent.created_at)}
                    </TableCell>
                    <TableCell className="font-mono text-xs">
                      {consent.user_ref.slice(0, 12)}…
                    </TableCell>
                    <TableCell className="text-foreground">{consent.partner_name}</TableCell>
                    <TableCell className="whitespace-normal">{consent.items.join(" · ")}</TableCell>
                    <TableCell>
                      <Badge variant={consent.status === "in_use" ? "secondary" : "destructive"}>
                        {consent.status.replace(/_/g, " ")}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>{consents.isPending ? "Loading consents…" : "No consents recorded yet."}</Note>
          )}
        </CardContent>
      </Card>

      <SectionCard
        title="Audit log"
        description="Latest gateway entries. People appear only as hashed subjects."
      >
        {(audit.data?.length ?? 0) > 0 ? (
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Actor</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Result</TableHead>
                <TableHead className="text-right">Trace</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {audit.data?.map((entry) => (
                <TableRow key={entry.seq}>
                  <TableCell className="tabular-nums">{formatColomboTime(entry.ts)}</TableCell>
                  <TableCell className="font-mono text-xs">
                    {entry.actor_type} · {entry.actor_id}
                  </TableCell>
                  <TableCell className="text-foreground">
                    {entry.action} · {entry.resource}
                  </TableCell>
                  <TableCell>
                    <Badge variant={entry.outcome === "allowed" ? "secondary" : "destructive"}>
                      {entry.outcome}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    {entry.trace_id ? (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setSelectedTraceId(entry.trace_id)}
                      >
                        Inspect trace
                      </Button>
                    ) : (
                      "—"
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>{audit.isPending ? "Loading audit log…" : "No audit entries yet."}</Note>
        )}
      </SectionCard>

      <SectionCard
        title="Issued records"
        description="Train bookings and safari permits issued through the gateway"
      >
        {(records.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {records.data?.map((booking) => (
              <Item key={booking.id} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {booking.service} · {booking.sandbox_ref} ({booking.status})
                  </ItemTitle>
                  <ItemDescription>
                    {booking.target} · {booking.service_date} · {booking.units} units ·{" "}
                    {booking.channel}
                  </ItemDescription>
                </ItemContent>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {records.isPending ? "Loading bookings…" : "No bookings or permits issued yet."}
          </Note>
        )}
      </SectionCard>

      <SectionCard
        title="Refused calls"
        description={m ? `${m.refused_calls} refused in this period` : undefined}
      >
        {(refusals.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {refusals.data?.map((call) => (
              <Item key={call.seq} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle className="text-destructive">{call.outcome}</ItemTitle>
                  <ItemDescription>
                    {call.actor_id} · {call.action} · {call.resource}
                  </ItemDescription>
                </ItemContent>
                <ItemActions className="gap-2">
                  <Note>{formatColomboTime(call.ts)}</Note>
                  {call.trace_id && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedTraceId(call.trace_id)}
                    >
                      Inspect trace
                    </Button>
                  )}
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>No refused calls recorded.</Note>
        )}
      </SectionCard>

      <Sheet
        open={Boolean(selectedTraceId)}
        onOpenChange={(open) => {
          if (!open) setSelectedTraceId(null);
        }}
      >
        <SheetContent side="right" className="overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>Pipeline trace</SheetTitle>
            <SheetDescription className="font-mono break-all">
              {selectedTraceId ?? ""}
            </SheetDescription>
          </SheetHeader>
          <div className="flex flex-col gap-4 px-4 pb-6">
            {auditTrace.isPending ? (
              <Note>Loading pipeline trace…</Note>
            ) : auditTrace.isError ? (
              <Note>{auditTrace.error.message}</Note>
            ) : auditTrace.data ? (
              <>
                <div className="flex flex-col gap-2">
                  <span className="font-medium text-foreground">Policy pipeline</span>
                  <div className="grid grid-cols-2 gap-1.5">
                    {auditTrace.data.pipeline_steps.map((item) => (
                      <div
                        key={item.step}
                        className="flex items-center justify-between border border-border/60 bg-muted/40 px-3 py-2"
                      >
                        <span className="font-mono">{item.step}</span>
                        <Badge
                          variant={
                            item.status === "failed"
                              ? "destructive"
                              : item.status === "passed"
                                ? "secondary"
                                : "outline"
                          }
                        >
                          {item.status}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>

                {auditTrace.data.meter_events.length > 0 && (
                  <KeyValueList
                    items={auditTrace.data.meter_events.map((event) => ({
                      label: `${event.action} (${event.channel})`,
                      value: `LKR ${event.fee_lkr}`,
                    }))}
                  />
                )}

                {auditTrace.data.bookings.length > 0 && (
                  <KeyValueList
                    items={auditTrace.data.bookings.map((booking) => ({
                      label: `${booking.service} · ${booking.target}`,
                      value: `${booking.sandbox_ref} (${booking.status})`,
                      mono: true,
                    }))}
                  />
                )}

                <div className="flex flex-col gap-2">
                  <span className="font-medium text-foreground">Audit entries</span>
                  <ItemGroup className="gap-2">
                    {auditTrace.data.audit_entries.map((entry) => (
                      <Item key={entry.seq} variant="muted" size="sm">
                        <ItemContent>
                          <ItemTitle>
                            #{entry.seq} · {entry.action} ({entry.outcome})
                          </ItemTitle>
                          <ItemDescription>
                            {entry.actor_type}: {entry.actor_id} · {formatColomboTime(entry.ts)}
                          </ItemDescription>
                        </ItemContent>
                      </Item>
                    ))}
                  </ItemGroup>
                </div>
              </>
            ) : null}
          </div>
        </SheetContent>
      </Sheet>
    </AdminPortal>
  );
}
