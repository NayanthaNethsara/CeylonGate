import { useState, type ReactNode } from "react";
import { PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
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
        <strong>35%</strong> from 1 Jan 2027
      </>
    ),
    detail:
      "Proposed by Wildlife department admin · reason: citizen requests refused on 9 weekends in November",
  },
  {
    id: "stay",
    title: (
      <>
        ETA rule R6_STAY_LENGTH: flag stays over{" "}
        <span className="text-muted-foreground line-through">30</span> → <strong>60</strong> days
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
      <PageHeader
        eyebrow="Rules the gateway enforces"
        title="Services and policies"
        description="Every change needs a second person to approve it, and takes effect on a set date. Nothing here is decided by AI."
      />

      <Card>
        <CardHeader>
          <CardTitle>Waiting for your approval</CardTitle>
          <CardDescription>You cannot approve a change you proposed.</CardDescription>
        </CardHeader>
        <CardContent>
          <ItemGroup>
            {pendingChanges.map((change) => {
              const outcome = outcomes[change.id] ?? "waiting";
              return (
                <Item key={change.id} variant="outline">
                  <ItemContent className="min-w-65">
                    <ItemTitle className="text-sm font-normal">{change.title}</ItemTitle>
                    <ItemDescription>{change.detail}</ItemDescription>
                  </ItemContent>
                  <ItemActions>
                    {outcome === "waiting" ? (
                      <>
                        <Button onClick={() => decide(change.id, "approved")}>Approve</Button>
                        <Button variant="outline" onClick={() => decide(change.id, "sent_back")}>
                          Send back
                        </Button>
                      </>
                    ) : (
                      <Badge variant={outcome === "approved" ? "default" : "outline"}>
                        {outcome === "approved" ? "Approved · scheduled" : "Sent back"}
                      </Badge>
                    )}
                  </ItemActions>
                </Item>
              );
            })}
          </ItemGroup>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Service catalogue</CardTitle>
          <CardDescription>
            Switching a service off stops partner and citizen access at once. Use it for outages or
            emergencies; it is logged.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table className="min-w-190">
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
                    <Badge variant={service.exposure === "MCP" ? "secondary" : "outline"}>
                      {service.exposure}
                    </Badge>{" "}
                    {service.mode}
                  </TableCell>
                  <TableCell>{service.decides}</TableCell>
                  <TableCell>{service.fee}</TableCell>
                  <TableCell>
                    <label
                      className={cn(
                        "inline-flex items-center gap-2",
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
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Platform rules</CardTitle>
          </CardHeader>
          <CardContent>
            <ItemGroup className="gap-2">
              {platformRules.map((rule) => (
                <Item key={rule.name} variant="muted" size="sm">
                  <ItemContent>
                    <ItemDescription>{rule.name}</ItemDescription>
                    <ItemTitle>{rule.value}</ItemTitle>
                  </ItemContent>
                  <ItemActions>
                    <a
                      href="#propose"
                      className={buttonVariants({ variant: "outline", size: "sm" })}
                    >
                      Propose change
                    </a>
                  </ItemActions>
                </Item>
              ))}
            </ItemGroup>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>ETA rules</CardTitle>
            <CardDescription>A flag sends the case to an officer</CardDescription>
          </CardHeader>
          <CardContent>
            <ItemGroup className="gap-2">
              {etaRules.map((rule) => (
                <Item key={rule.code} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{rule.code}</ItemTitle>
                    <ItemDescription>{rule.text}</ItemDescription>
                  </ItemContent>
                  {rule.pending && (
                    <ItemActions>
                      <Badge variant="destructive">Change pending</Badge>
                    </ItemActions>
                  )}
                </Item>
              ))}
            </ItemGroup>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Change history</CardTitle>
        </CardHeader>
        <CardContent>
          <Item variant="outline" size="sm">
            <ItemContent>
              <ItemTitle>Group permit fee set to LKR 200</ItemTitle>
              <ItemDescription>
                20 Nov · proposed by Wildlife admin · approved by A. Rajapaksha
              </ItemDescription>
            </ItemContent>
          </Item>
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
