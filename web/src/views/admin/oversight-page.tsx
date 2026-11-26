import { useState } from "react";
import { Segmented } from "@/components/segmented";
import { StatRow } from "@/components/stat-row";
import { Eyebrow, Note, Row, SectionHeading } from "@/components/typography";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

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

const revenue = [
  { service: "Railways", amount: "LKR 27,180" },
  { service: "Wildlife", amount: "LKR 18,890" },
  { service: "Immigration (ETA)", amount: "LKR 12,350" },
];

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

function TrafficChart() {
  return (
    <section aria-label="Traffic by hour" className="flex flex-col gap-3">
      <div className="flex flex-wrap justify-between gap-2">
        <Eyebrow>Requests by hour · 06:00 to 18:00</Eyebrow>
        <span className="flex gap-4 text-xs">
          <span className="flex items-center gap-1.5">
            <span aria-hidden="true" className="size-2.5 bg-chart-partner" />
            Partners (paid)
          </span>
          <span className="flex items-center gap-1.5">
            <span aria-hidden="true" className="size-2.5 bg-chart-citizen" />
            Citizens (free)
          </span>
        </span>
      </div>
      <ol className="grid h-45 grid-cols-13 items-end gap-1.5 border-b border-border-strong sm:gap-3">
        {trafficByHour.map((slot) => (
          <li
            key={slot.hour}
            aria-label={`${slot.hour}:00 partners ${slot.partner}, citizens ${slot.citizen}`}
            className="flex h-full items-end gap-0.5"
          >
            <div className="flex-1 bg-chart-partner" style={{ height: `${slot.partner}%` }} />
            <div className="flex-1 bg-chart-citizen" style={{ height: `${slot.citizen}%` }} />
          </li>
        ))}
      </ol>
      <div
        aria-hidden="true"
        className="grid grid-cols-13 gap-1.5 font-mono text-xs text-muted-foreground sm:gap-3"
      >
        {trafficByHour.map((slot) => (
          <span key={slot.hour} className="text-center">
            {slot.hour}
          </span>
        ))}
      </div>
    </section>
  );
}

export function OversightPage() {
  const [period, setPeriod] = useState("today");
  const [lastCheck, setLastCheck] = useState("14:05");

  return (
    <AdminPortal member="auditor">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b pb-5">
        <div className="flex flex-col gap-2">
          <Eyebrow>Today · Wed 2 Dec 2026</Eyebrow>
          <h1 className="font-heading text-[26px] leading-tight font-semibold tracking-tight sm:text-[32px]">
            Who used government services, and on what terms
          </h1>
        </div>
        <Segmented label="Period" options={periods} value={period} onChange={setPeriod} />
      </div>

      <StatRow
        stats={[
          { value: "LKR 58,420", label: "State revenue from partner fees", tone: "primary" },
          { value: "4,912", label: "Partner calls" },
          { value: "1,306", label: "Citizen requests, free" },
          { value: "3", label: "Cases waiting for officers" },
          { value: "6%", label: "Officer overrides of AI advice" },
        ]}
      />

      <TrafficChart />

      <div className="grid gap-10 md:grid-cols-2 xl:grid-cols-3">
        <section aria-label="Revenue by service" className="flex flex-col">
          <SectionHeading>Revenue by service</SectionHeading>
          {revenue.map((item) => (
            <Row key={item.service}>
              <span>{item.service}</span>
              <span className="text-foreground">{item.amount}</span>
            </Row>
          ))}
          <Note className="pt-2">Citizen requests are recorded at LKR 0.</Note>
        </section>

        <section id="ai" aria-label="AI decisions" className="flex flex-col">
          <SectionHeading>Officer decisions vs AI advice</SectionHeading>
          <Row>
            <span>Agreed with advice</span>
            <span className="text-foreground">47</span>
          </Row>
          <Row>
            <span>Overrode advice</span>
            <span className="font-semibold text-destructive">3</span>
          </Row>
          <Row>
            <span>Approved by policy, no officer</span>
            <span className="text-foreground">412</span>
          </Row>
          <a href="#ai" className="pt-2.5 text-sm">
            Review the 3 overrides
          </a>
        </section>

        <section id="audit" aria-label="Audit chain" className="flex flex-col gap-3">
          <SectionHeading>Audit chain</SectionHeading>
          <div className="flex flex-col gap-0.5">
            <span className="font-heading text-xl font-semibold text-primary">
              Verified, no breaks
            </span>
            <span className="text-[13px] text-muted-foreground">
              62,118 entries · last check {lastCheck}
            </span>
          </div>
          <Row className="border-t">
            <span>Latest entry hash</span>
            <span className="font-mono text-foreground">9f3c…a71e</span>
          </Row>
          <Button
            variant="outline"
            size="sm"
            className="self-start"
            onClick={() => setLastCheck("just now")}
          >
            Verify again
          </Button>
        </section>
      </div>

      <section aria-label="Delegated tasks now" className="flex flex-col">
        <SectionHeading>Delegated tasks now (A2A)</SectionHeading>
        {liveTasks.map((task) => (
          <div key={task.id} className="flex flex-wrap items-center gap-x-6 gap-y-1 border-b py-3">
            <span className="font-mono text-[13px] text-foreground">{task.id}</span>
            <span className="min-w-[240px] flex-1">{task.summary}</span>
            <span className="text-[13px] text-muted-foreground">{task.waiting}</span>
            <a href={`#trace-${task.id}`} className="font-mono text-[13px]">
              trace ↗
            </a>
          </div>
        ))}
      </section>

      <section id="consents" aria-label="Consent log" className="flex flex-col gap-2.5">
        <Eyebrow>Consent log · who allowed what</Eyebrow>
        <Table className="min-w-[760px]">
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
                <TableCell className="font-mono">{consent.time}</TableCell>
                <TableCell className="font-mono">{consent.person}</TableCell>
                <TableCell className="text-foreground">{consent.partner}</TableCell>
                <TableCell>{consent.allowed}</TableCell>
                <TableCell
                  className={cn(
                    "font-semibold",
                    consent.ended ? "text-destructive" : "text-primary",
                  )}
                >
                  {consent.status}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </section>

      <section aria-label="Refused calls" className="flex flex-col">
        <SectionHeading>Refused calls</SectionHeading>
        {refusedCalls.map((call) => (
          <div key={call.code} className="flex flex-wrap gap-x-6 gap-y-1 border-b py-3">
            <span className="font-mono text-[13px] text-muted-foreground">{call.time}</span>
            <span className="min-w-[220px] font-mono text-[13px] text-destructive">
              {call.code}
            </span>
            <span>{call.detail}</span>
          </div>
        ))}
      </section>
    </AdminPortal>
  );
}
