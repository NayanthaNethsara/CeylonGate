import { Persona } from "@/components/portal-layout";
import { StatRow } from "@/components/stat-row";
import { Eyebrow, Note, PageIntro, Row, SectionHeading, Tag } from "@/components/typography";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { PartnerPortal } from "@/views/partner/partner-portal";

const services = [
  {
    name: "Railways · search and book",
    exposure: "MCP",
    usage: "direct tools, instant",
    consent: "For bookings",
    fee: "LKR 1 search · 50 booking",
  },
  {
    name: "Wildlife · Yala status and permits",
    exposure: "MCP",
    usage: "direct tools, instant",
    consent: "For permits",
    fee: "LKR 1 status · 50 permit",
  },
  {
    name: "Immigration · ETA application",
    exposure: "A2A",
    usage: "hand over, get outcome later",
    consent: "Always",
    fee: "LKR 50 on completion",
  },
];

const tasks = [
  {
    id: "case_0412",
    summary: "ETA · 3 travellers · 2 approved, 1 with an immigration officer",
    state: "Working",
    tone: "primary" as const,
    next: "Decision due by 16:12",
  },
  {
    id: "case_0407",
    summary: "ETA · 2 travellers · government asked for the return date",
    state: "Input required",
    tone: "problem" as const,
    next: "Waiting for your guest",
  },
  {
    id: "case_0398",
    summary: "ETA · 4 travellers · all approved · signed outcome sent",
    state: "Completed",
    tone: "neutral" as const,
    next: "Billed LKR 50",
  },
];

const billing = [
  { item: "Railways bookings · 121 × 50", amount: "LKR 6,050" },
  { item: "Safari permits · 65 × 50", amount: "LKR 3,250" },
  { item: "ETA completions · 64 × 50", amount: "LKR 3,200" },
  { item: "Searches and status · 2,460 × 1", amount: "LKR 2,460" },
];

const connection = [
  { label: "MCP endpoint", value: "https://gate.gov.lk.demo/mcp", mono: true },
  {
    label: "Government agent card (A2A)",
    value: "https://gate.gov.lk.demo/.well-known/agent-card.json",
    mono: true,
  },
  {
    label: "Your webhook for updates",
    value: "https://concierge.cinnamon.demo/webhooks/ceylongate",
    mono: true,
  },
  {
    label: "Sign-in for your agent",
    value: "Agent identity issued by the government identity server (client credentials)",
  },
];

export function PartnerOverviewPage() {
  return (
    <PartnerPortal actions={<Persona role="Active partner" name="Cinnamon Life · Colombo" />}>
      <PageIntro
        eyebrow="December 2026 · so far"
        title="Your guests used four government services"
        description="Everything your agent did through CeylonGate, what it cost, and what is still with the government."
      />

      <StatRow
        stats={[
          { value: "186", label: "Train and safari bookings" },
          { value: "64", label: "ETA tasks completed" },
          { value: "2", label: "Tasks still with the government" },
          { value: "LKR 14,960", label: "Fees so far this month", tone: "primary" },
        ]}
      />

      <section id="services" aria-label="Services" className="flex flex-col gap-2.5">
        <Eyebrow>Services you can use</Eyebrow>
        <Table className="min-w-[720px]">
          <TableHeader>
            <TableRow>
              <TableHead>Service</TableHead>
              <TableHead>How your agent uses it</TableHead>
              <TableHead>Needs guest consent</TableHead>
              <TableHead>Fee</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {services.map((service) => (
              <TableRow key={service.name}>
                <TableCell className="text-foreground">{service.name}</TableCell>
                <TableCell>
                  <span className="font-mono text-primary">{service.exposure}</span> ·{" "}
                  {service.usage}
                </TableCell>
                <TableCell>{service.consent}</TableCell>
                <TableCell>{service.fee}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <Note>
          Part of every train and park is kept for citizens and cannot be booked by partners.
        </Note>
      </section>

      <section id="tasks" aria-label="Delegated tasks" className="flex flex-col">
        <SectionHeading>Delegated tasks</SectionHeading>
        {tasks.map((task) => (
          <div
            key={task.id}
            className="flex flex-wrap items-center gap-x-6 gap-y-2 border-b py-3.5"
          >
            <span className="font-mono text-[13px] text-foreground">{task.id}</span>
            <span className="min-w-[240px] flex-1">{task.summary}</span>
            <Tag tone={task.tone} className="self-center">
              {task.state}
            </Tag>
            <span className="min-w-[160px] text-[13px] text-muted-foreground">{task.next}</span>
          </div>
        ))}
      </section>

      <div className="grid gap-10 lg:grid-cols-2">
        <section id="billing" aria-label="Billing" className="flex flex-col">
          <SectionHeading>Billing · December so far</SectionHeading>
          {billing.map((line) => (
            <Row key={line.item}>
              <span>{line.item}</span>
              <span className="text-foreground">{line.amount}</span>
            </Row>
          ))}
          <Row className="items-baseline border-b-0">
            <span className="font-semibold text-foreground">Total</span>
            <span className="font-heading text-2xl font-bold text-foreground">LKR 14,960</span>
          </Row>
        </section>

        <section id="connect" aria-label="Connect your agent" className="flex flex-col">
          <SectionHeading>Connect your agent</SectionHeading>
          {connection.map((item) => (
            <div key={item.label} className="flex flex-col gap-1 border-b py-3">
              <span className="text-[13px] text-muted-foreground">{item.label}</span>
              <span
                className={
                  item.mono ? "font-mono text-[13px] break-all text-foreground" : "text-foreground"
                }
              >
                {item.value}
              </span>
            </div>
          ))}
        </section>
      </div>
    </PartnerPortal>
  );
}
