import { useState, type ReactNode } from "react";
import { Eyebrow, Note, PageIntro, Row, SectionHeading } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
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

type ChangeOutcome = "waiting" | "approved" | "sent_back";

const pendingChanges: { id: string; title: ReactNode; detail: string }[] = [
  {
    id: "quota",
    title: (
      <>
        Yala citizen quota: <span className="text-muted-foreground line-through">30%</span> →{" "}
        <strong className="text-foreground">35%</strong> from 1 Jan 2027
      </>
    ),
    detail:
      "Proposed by Wildlife department admin · reason: citizen requests refused on 9 weekends in November",
  },
  {
    id: "stay",
    title: (
      <>
        ETA rule <span className="font-mono text-sm">R6_STAY_LENGTH</span>: flag stays over{" "}
        <span className="text-muted-foreground line-through">30</span> →{" "}
        <strong className="text-foreground">60</strong> days
      </>
    ),
    detail:
      "Proposed by Immigration department admin · effect: about 40 fewer cases a week sent to officers",
  },
];

const initialServices = [
  {
    name: "Train search and booking",
    owner: "Railways",
    exposure: "MCP",
    mode: "direct",
    decides: "Capacity changes",
    fee: "1 / 50",
    live: true,
  },
  {
    name: "Yala status and permits",
    owner: "Wildlife",
    exposure: "MCP",
    mode: "direct",
    decides: "Closures, group permits, refunds",
    fee: "1 / 50",
    live: true,
  },
  {
    name: "Group permit requests",
    owner: "Wildlife",
    exposure: "A2A",
    mode: "delegated",
    decides: "Always (warden)",
    fee: "200 on completion",
    live: true,
  },
  {
    name: "ETA application",
    owner: "Immigration",
    exposure: "A2A",
    mode: "delegated",
    decides: "Any rule flags a traveller",
    fee: "50 on completion",
    live: true,
  },
];

const platformRules = [
  { name: "Seats and permits kept for citizens", value: "30%" },
  { name: "Unused citizen share opens to partners", value: "48 h before" },
  { name: "Consent lasts", value: "30 min" },
  { name: "Default partner rate limit", value: "60 / min" },
  { name: "Train bookings per person per day", value: "2" },
];

const etaRules = [
  { code: "R1_PASSPORT_VALIDITY", text: "Passport valid under 6 months after arrival" },
  { code: "R2_NAME_MISMATCH", text: "Name differs from an earlier visit" },
  { code: "R3_PRIOR_OVERSTAY", text: "Any earlier overstay" },
  { code: "R4_WATCHLIST", text: "On the watchlist (high priority)" },
  { code: "R6_STAY_LENGTH", text: "Stay over 30 days", pending: true },
];

export function PoliciesPage() {
  const [outcomes, setOutcomes] = useState<Record<string, ChangeOutcome>>({});
  const [services, setServices] = useState(initialServices);

  function decide(id: string, outcome: ChangeOutcome) {
    setOutcomes({ ...outcomes, [id]: outcome });
  }

  function setLive(name: string, live: boolean) {
    setServices(
      services.map((service) => (service.name === name ? { ...service, live } : service)),
    );
  }

  return (
    <AdminPortal>
      <PageIntro
        eyebrow="Rules the gateway enforces"
        title="Services and policies"
        description="Every change needs a second person to approve it, and takes effect on a set date. Nothing here is decided by AI."
      />

      <section aria-label="Waiting for approval" className="flex flex-col">
        <SectionHeading>Waiting for your approval</SectionHeading>
        {pendingChanges.map((change) => {
          const outcome = outcomes[change.id] ?? "waiting";
          return (
            <div
              key={change.id}
              className="flex flex-wrap items-center gap-x-6 gap-y-3 border-b py-4"
            >
              <div className="flex min-w-[280px] flex-1 flex-col gap-1">
                <span className="text-base text-foreground">{change.title}</span>
                <span className="text-[13px] text-muted-foreground">{change.detail}</span>
              </div>
              {outcome === "waiting" ? (
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => decide(change.id, "approved")}>
                    Approve
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => decide(change.id, "sent_back")}
                  >
                    Send back
                  </Button>
                </div>
              ) : (
                <span
                  role="status"
                  className={cn(
                    "text-sm font-semibold",
                    outcome === "approved" ? "text-primary" : "text-foreground",
                  )}
                >
                  {outcome === "approved" ? "Approved · scheduled" : "Sent back to proposer"}
                </span>
              )}
            </div>
          );
        })}
      </section>

      <section aria-label="Service catalogue" className="flex flex-col gap-2.5">
        <Eyebrow>Service catalogue</Eyebrow>
        <Table className="min-w-[820px]">
          <TableHeader>
            <TableRow>
              <TableHead>Service</TableHead>
              <TableHead>Owner</TableHead>
              <TableHead>Exposed as</TableHead>
              <TableHead>Person must decide when</TableHead>
              <TableHead>Partner fee</TableHead>
              <TableHead>Live</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {services.map((service) => (
              <TableRow key={service.name}>
                <TableCell className="text-foreground">{service.name}</TableCell>
                <TableCell>{service.owner}</TableCell>
                <TableCell>
                  <span className="font-mono text-primary">{service.exposure}</span> {service.mode}
                </TableCell>
                <TableCell>{service.decides}</TableCell>
                <TableCell>{service.fee}</TableCell>
                <TableCell>
                  <label
                    className={cn(
                      "inline-flex min-h-11 items-center gap-2",
                      !service.live && "text-destructive",
                    )}
                  >
                    <Switch
                      checked={service.live}
                      onCheckedChange={(live) => setLive(service.name, live)}
                      aria-label={`${service.name} live`}
                    />
                    {service.live ? "On" : "Off"}
                  </label>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <Note>
          Switching a service off stops partner and citizen access at once. Use it for outages or
          emergencies; it is logged.
        </Note>
      </section>

      <div className="grid gap-10 lg:grid-cols-2">
        <section aria-label="Platform rules" className="flex flex-col">
          <SectionHeading>Platform rules</SectionHeading>
          {platformRules.map((rule) => (
            <Row key={rule.name} className="items-center">
              <span>{rule.name}</span>
              <span className="flex items-center gap-4">
                <span className="text-foreground">{rule.value}</span>
                <a href="#propose" className="text-sm">
                  Propose change
                </a>
              </span>
            </Row>
          ))}
        </section>

        <section aria-label="ETA rules" className="flex flex-col">
          <SectionHeading>ETA rules · a flag sends the case to an officer</SectionHeading>
          {etaRules.map((rule) => (
            <div key={rule.code} className="flex flex-wrap gap-x-4 gap-y-1 border-b py-3">
              <span className="min-w-[190px] font-mono text-[13px] text-foreground">
                {rule.code}
              </span>
              <span>
                {rule.text}
                {rule.pending && <span className="text-destructive"> · change pending</span>}
              </span>
            </div>
          ))}
        </section>
      </div>

      <section aria-label="Change history" className="flex flex-col">
        <SectionHeading>Change history</SectionHeading>
        <div className="flex flex-wrap gap-x-6 gap-y-1 border-b py-3">
          <span className="font-mono text-[13px] text-muted-foreground">20 Nov</span>
          <span className="text-foreground">Group permit fee set to LKR 200</span>
          <span className="text-[13px] text-muted-foreground">
            Proposed by Wildlife admin · approved by A. Rajapaksha
          </span>
        </div>
      </section>
    </AdminPortal>
  );
}
