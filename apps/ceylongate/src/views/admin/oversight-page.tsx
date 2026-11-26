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
import { useAuditLogs, useGovernanceMetrics, useIssuedRecords } from "@/lib/queries";
import { AdminPortal } from "@/views/admin/admin-portal";

function liveHint(loading: boolean): string {
  return loading
    ? "Loading from the gateway…"
    : "Sign in as an auditor with the gateway running to see live entries.";
}

const periods = [
  { value: "today", label: "Today" },
  { value: "week", label: "7 days" },
  { value: "month", label: "Month" },
];

const trafficByHour = [
  { hour: "06", partner: 20, citizen: 14 },
  { hour: "07", partner: 34, citizen: 22 },
  { hour: "08", partner: 55, citizen: 30 },
  { hour: "09", partner: 72, citizen: 28 },
  { hour: "10", partner: 80, citizen: 26 },
  { hour: "11", partner: 76, citizen: 24 },
  { hour: "12", partner: 64, citizen: 32 },
  { hour: "13", partner: 70, citizen: 36 },
  { hour: "14", partner: 88, citizen: 30 },
  { hour: "15", partner: 92, citizen: 27 },
  { hour: "16", partner: 74, citizen: 34 },
  { hour: "17", partner: 58, citizen: 40 },
  { hour: "18", partner: 40, citizen: 42 },
];

const trafficConfig = {
  partner: { label: "Partners (paid)", color: "var(--chart-1)" },
  citizen: { label: "Citizens (free)", color: "var(--chart-2)" },
} satisfies ChartConfig;

const liveTasks = [
  {
    id: "case_0412",
    summary: "Cinnamon Life · ETA · submitted → asked partner → answered → with officer",
    waiting: "waiting 12 min",
  },
  {
    id: "case_0409",
    summary: "Hill Country Tours · ETA · with officer (passport validity)",
    waiting: "waiting 1 h 4 min",
  },
];

const consents = [
  {
    time: "14:01",
    person: "usr_7c2e…",
    partner: "Cinnamon Life",
    allowed: "3 seats Kandy–Ella 5 Dec · Yala Block 5, 6 Dec · ETA × 3",
    status: "In use",
  },
  {
    time: "13:47",
    person: "usr_51a9…",
    partner: "Hill Country Tours",
    allowed: "ETA × 2",
    status: "In use",
  },
  {
    time: "13:20",
    person: "usr_0d4b…",
    partner: "Test Partner",
    allowed: "2 seats Colombo–Kandy 4 Dec",
    status: "Ended by revocation",
    ended: true,
  },
];

const refusedCalls = [
  { time: "14:06", code: "PARTNER_REVOKED", detail: "Test Partner tried railways.book_seats" },
  {
    time: "13:55",
    code: "NO_PARTNER_AVAILABILITY",
    detail: "Coastal Stays asked for citizen-reserved seats on 5 Dec",
  },
];

export function OversightPage() {
  const [period, setPeriod] = useState("today");
  const [lastCheck, setLastCheck] = useState("14:05");
  const metrics = useGovernanceMetrics().data;
  const audit = useAuditLogs(15);
  const records = useIssuedRecords(8);

  return (
    <AdminPortal member="auditor">
      <PageHeader
        eyebrow="Today · Wed 2 Dec 2026"
        title="Who used government services, and on what terms"
        action={
          <div className="flex items-center gap-3">
            <DataSourceBadge live={Boolean(metrics)} />
            <ChoiceToggle label="Period" choices={periods} value={period} onChange={setPeriod} />
          </div>
        }
      />

      <StatRow
        stats={[
          {
            value: metrics ? `LKR ${metrics.total_revenue_lkr.toLocaleString()}` : "LKR 58,420",
            label: "State revenue from partner fees",
            tone: "primary",
          },
          {
            value: metrics ? metrics.commercial_calls.toLocaleString() : "4,912",
            label: "Partner calls",
          },
          {
            value: metrics ? metrics.free_calls.toLocaleString() : "1,306",
            label: "Citizen requests, free",
          },
          { value: "3", label: "Cases waiting for officers" },
          { value: "6%", label: "Officer overrides of AI advice" },
        ]}
      />

      <SectionCard title="Requests by hour" description="06:00 to 18:00">
        <ChartContainer config={trafficConfig} className="aspect-auto h-60 w-full">
          <BarChart data={trafficByHour} margin={{ top: 8, right: 8, left: 8 }}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="hour" tickLine={false} axisLine={false} />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ChartLegend content={<ChartLegendContent />} />
            <Bar dataKey="partner" fill="var(--color-partner)" isAnimationActive={false} />
            <Bar dataKey="citizen" fill="var(--color-citizen)" isAnimationActive={false} />
          </BarChart>
        </ChartContainer>
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <SectionCard
          title="Revenue by service"
          description="Citizen requests are recorded at LKR 0"
        >
          <KeyValueList
            items={[
              { label: "Railways", value: "LKR 27,180" },
              { label: "Wildlife", value: "LKR 18,890" },
              { label: "Immigration (ETA)", value: "LKR 12,350" },
            ]}
          />
        </SectionCard>

        <Card id="ai">
          <CardHeader>
            <CardTitle>Officer decisions vs AI advice</CardTitle>
          </CardHeader>
          <CardContent>
            <KeyValueList
              items={[
                { label: "Agreed with advice", value: "47" },
                { label: "Overrode advice", value: "3", tone: "problem" },
                { label: "Approved by policy, no officer", value: "412" },
              ]}
            />
          </CardContent>
          <CardFooter>
            <a href="#ai">Review the 3 overrides</a>
          </CardFooter>
        </Card>

        <Card id="audit">
          <CardHeader>
            <CardTitle>Audit chain</CardTitle>
            <CardDescription>62,118 entries · last check {lastCheck}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            <span className="text-base font-semibold text-primary">Verified, no breaks</span>
            <KeyValueList items={[{ label: "Latest entry hash", value: "9f3c…a71e" }]} />
          </CardContent>
          <CardFooter>
            <Button variant="outline" onClick={() => setLastCheck("just now")}>
              Verify again
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title="Delegated tasks now (A2A)">
        <ItemGroup className="gap-2">
          {liveTasks.map((task) => (
            <Item key={task.id} variant="outline" size="sm">
              <ItemContent>
                <ItemTitle>{task.id}</ItemTitle>
                <ItemDescription>{task.summary}</ItemDescription>
              </ItemContent>
              <ItemActions>
                <span className="text-muted-foreground">{task.waiting}</span>
                <a href={`#trace-${task.id}`}>trace ↗</a>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </SectionCard>

      <Card id="consents">
        <CardHeader>
          <CardTitle>Consent log</CardTitle>
          <CardDescription>
            Who allowed what. People are shown as hashed references.
          </CardDescription>
        </CardHeader>
        <CardContent>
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
              {consents.map((consent) => (
                <TableRow key={consent.person}>
                  <TableCell>{consent.time}</TableCell>
                  <TableCell>{consent.person}</TableCell>
                  <TableCell className="text-foreground">{consent.partner}</TableCell>
                  <TableCell className="whitespace-normal">{consent.allowed}</TableCell>
                  <TableCell>
                    <Badge variant={consent.ended ? "destructive" : "secondary"}>
                      {consent.status}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <SectionCard
        title="Audit log"
        description="Latest gateway entries. People appear only as hashed subjects."
        action={<DataSourceBadge live={Boolean(audit.data)} />}
      >
        {audit.data ? (
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>Time</TableHead>
                <TableHead>Caller</TableHead>
                <TableHead>Action</TableHead>
                <TableHead>Scope</TableHead>
                <TableHead className="text-right">Fee</TableHead>
                <TableHead>Result</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {audit.data.map((entry) => (
                <TableRow key={entry.id}>
                  <TableCell>{new Date(entry.timestamp).toLocaleTimeString()}</TableCell>
                  <TableCell>{entry.client_id ?? entry.actor_type}</TableCell>
                  <TableCell className="text-foreground">
                    {entry.action} · {entry.resource}
                  </TableCell>
                  <TableCell>{entry.scope_used}</TableCell>
                  <TableCell className="text-right">LKR {entry.fee_lkr}</TableCell>
                  <TableCell>
                    <Badge
                      variant={
                        entry.status.toUpperCase() === "ALLOWED" ? "secondary" : "destructive"
                      }
                    >
                      {entry.status}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>{liveHint(audit.isFetching)}</Note>
        )}
      </SectionCard>

      <SectionCard
        title="Issued records"
        description="Train bookings and safari permits issued through the gateway"
        action={<DataSourceBadge live={Boolean(records.data)} />}
      >
        {records.data ? (
          <ItemGroup className="gap-2">
            {records.data.train_bookings.map((booking) => (
              <Item key={booking.pnr} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    PNR {booking.pnr} · {booking.train_code}
                  </ItemTitle>
                  <ItemDescription>
                    {booking.travel_date} · {booking.seat_count} seats · LKR{" "}
                    {booking.total_fare_lkr.toLocaleString()} ·{" "}
                    {booking.actor_agent_id ?? "citizen"}
                  </ItemDescription>
                </ItemContent>
              </Item>
            ))}
            {records.data.permits.map((permit) => (
              <Item key={permit.permit_number} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    Permit {permit.permit_number} · {permit.block_code}
                  </ItemTitle>
                  <ItemDescription>
                    {permit.visit_date} · {permit.visitor_count} people ·{" "}
                    {permit.actor_agent_id ?? "citizen"}
                  </ItemDescription>
                </ItemContent>
              </Item>
            ))}
            {records.data.train_bookings.length + records.data.permits.length === 0 && (
              <Note>No bookings or permits issued yet.</Note>
            )}
          </ItemGroup>
        ) : (
          <Note>{liveHint(records.isFetching)}</Note>
        )}
      </SectionCard>

      <SectionCard
        title="Refused calls"
        description={metrics ? `${metrics.denied_calls} refused in total` : undefined}
      >
        <ItemGroup className="gap-2">
          {refusedCalls.map((call) => (
            <Item key={call.code} variant="muted" size="sm">
              <ItemContent>
                <ItemTitle className="text-destructive">{call.code}</ItemTitle>
                <ItemDescription>{call.detail}</ItemDescription>
              </ItemContent>
              <ItemActions>
                <Note>{call.time}</Note>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </SectionCard>
    </AdminPortal>
  );
}
