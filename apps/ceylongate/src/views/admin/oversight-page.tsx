import { useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { DataSourceBadge } from "@/components/data-source-badge";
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
  useConsentLog,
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
  const metrics = useAuditorMetrics(period);
  const audit = useAudit();
  const refusals = useRefusals();
  const verify = useVerify();
  const consents = useConsentLog();
  const overrides = useOverrides();
  const liveTasks = useLiveTasks();
  const records = useRecords();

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
          <div className="flex items-center gap-3">
            <DataSourceBadge live={Boolean(m)} />
            <ChoiceToggle label="Period" choices={periods} value={period} onChange={setPeriod} />
          </div>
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

      <SectionCard
        title="Requests by hour"
        description="Asia/Colombo"
        action={<DataSourceBadge live={Boolean(m)} />}
      >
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
          <CardFooter>
            <Button
              type="button"
              variant="outline"
              disabled={verify.isFetching}
              onClick={() => void verify.refetch()}
            >
              {verify.isFetching ? "Verifying…" : "Verify again"}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard
        title="Delegated tasks now (A2A)"
        action={<DataSourceBadge live={Boolean(liveTasks.data)} />}
      >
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
                    <TableCell>{formatColomboTime(consent.created_at)}</TableCell>
                    <TableCell>{consent.user_ref.slice(0, 12)}…</TableCell>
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
        action={<DataSourceBadge live={Boolean(audit.data)} />}
      >
        {(audit.data?.length ?? 0) > 0 ? (
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Actor</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Result</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {audit.data?.map((entry) => (
                <TableRow key={entry.seq}>
                  <TableCell>{formatColomboTime(entry.ts)}</TableCell>
                  <TableCell>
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
        action={<DataSourceBadge live={Boolean(records.data)} />}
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
                <ItemActions>
                  <Note>{formatColomboTime(call.ts)}</Note>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>No refused calls recorded.</Note>
        )}
      </SectionCard>
    </AdminPortal>
  );
}
