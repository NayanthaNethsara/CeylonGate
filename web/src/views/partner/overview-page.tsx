import { Persona } from "@/components/portal-layout";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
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
    variant: "default" as const,
    next: "Decision due by 16:12",
  },
  {
    id: "case_0407",
    summary: "ETA · 2 travellers · government asked for the return date",
    state: "Input required",
    variant: "destructive" as const,
    next: "Waiting for your guest",
  },
  {
    id: "case_0398",
    summary: "ETA · 4 travellers · all approved · signed outcome sent",
    state: "Completed",
    variant: "outline" as const,
    next: "Billed LKR 50",
  },
];

export function PartnerOverviewPage() {
  return (
    <PartnerPortal actions={<Persona role="Active partner" name="Cinnamon Life · Colombo" />}>
      <PageHeader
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

      <Card id="services">
        <CardHeader>
          <CardTitle>Services you can use</CardTitle>
          <CardDescription>
            Part of every train and park is kept for citizens and cannot be booked by partners.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Table className="min-w-160">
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
                    <Badge variant={service.exposure === "MCP" ? "secondary" : "outline"}>
                      {service.exposure}
                    </Badge>{" "}
                    {service.usage}
                  </TableCell>
                  <TableCell>{service.consent}</TableCell>
                  <TableCell>{service.fee}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <SectionCard title="Delegated tasks">
        <ItemGroup className="gap-2">
          {tasks.map((task) => (
            <Item key={task.id} variant="outline" size="sm">
              <ItemContent className="min-w-55">
                <ItemTitle>{task.id}</ItemTitle>
                <ItemDescription>{task.summary}</ItemDescription>
              </ItemContent>
              <ItemActions>
                <span className="text-muted-foreground">{task.next}</span>
                <Badge variant={task.variant}>{task.state}</Badge>
              </ItemActions>
            </Item>
          ))}
        </ItemGroup>
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card id="billing">
          <CardHeader>
            <CardTitle>Billing</CardTitle>
            <CardDescription>December so far</CardDescription>
          </CardHeader>
          <CardContent>
            <KeyValueList
              items={[
                { label: "Railways bookings · 121 × 50", value: "LKR 6,050" },
                { label: "Safari permits · 65 × 50", value: "LKR 3,250" },
                { label: "ETA completions · 64 × 50", value: "LKR 3,200" },
                { label: "Searches and status · 2,460 × 1", value: "LKR 2,460" },
              ]}
            />
          </CardContent>
          <CardFooter className="justify-between border-t">
            <span className="font-semibold text-foreground">Total</span>
            <span className="text-lg font-bold text-foreground">LKR 14,960</span>
          </CardFooter>
        </Card>

        <SectionCard title="Connect your agent">
          <KeyValueList
            items={[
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
                value: "Client credentials from the government identity server",
              },
            ]}
          />
        </SectionCard>
      </div>
    </PartnerPortal>
  );
}
