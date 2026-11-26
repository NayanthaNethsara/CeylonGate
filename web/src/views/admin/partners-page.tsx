import { useState } from "react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldContent,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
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

const requestedScopes = [
  { scope: "railways:read · book", purpose: "Search and book Kandy–Ella seats for guests" },
  { scope: "wildlife:read · book", purpose: "Yala status and safari permits" },
  { scope: "immigration:eta.submit", purpose: "Submit ETA applications (outcome only)" },
];

const initialPartners = [
  {
    name: "Hill Country Tours (demo)",
    access: "railways · wildlife · eta",
    calls: "1,284",
    fees: "LKR 41,350",
    active: true,
  },
  {
    name: "Coastal Stays (demo)",
    access: "railways · eta",
    calls: "412",
    fees: "LKR 12,900",
    active: true,
  },
  { name: "Test Partner", access: "railways", calls: "96", fees: "LKR 0", active: false },
];

type Application = "pending" | "approved" | "rejected";

export function PartnersPage() {
  const [granted, setGranted] = useState(requestedScopes.map((item) => item.scope));
  const [application, setApplication] = useState<Application>("pending");
  const [partners, setPartners] = useState(initialPartners);

  function toggleScope(scope: string, checked: boolean) {
    setGranted(checked ? [...granted, scope] : granted.filter((item) => item !== scope));
  }

  function setAccess(name: string, active: boolean) {
    setPartners(
      partners.map((partner) => (partner.name === name ? { ...partner, active } : partner)),
    );
  }

  return (
    <AdminPortal>
      <PageHeader
        eyebrow="Partner onboarding"
        title="Cinnamon Life wants to use three services"
        description="You decide which services a partner may use and how often. You can switch any partner off at once."
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle>Requested access</CardTitle>
            <CardDescription>Tick what to grant</CardDescription>
          </CardHeader>
          <CardContent>
            <FieldGroup>
              <FieldSet>
                <FieldLegend variant="label" className="sr-only">
                  Requested access
                </FieldLegend>
                {requestedScopes.map((item) => (
                  <Field key={item.scope} orientation="horizontal">
                    <Checkbox
                      id={item.scope}
                      checked={granted.includes(item.scope)}
                      onCheckedChange={(checked) => toggleScope(item.scope, checked)}
                      disabled={application !== "pending"}
                    />
                    <FieldContent>
                      <FieldLabel htmlFor={item.scope}>{item.scope}</FieldLabel>
                      <FieldDescription>{item.purpose}</FieldDescription>
                    </FieldContent>
                  </Field>
                ))}
              </FieldSet>
              <div className="grid gap-4 sm:grid-cols-[160px_1fr]">
                <Field>
                  <FieldLabel htmlFor="rate">Rate limit (per minute)</FieldLabel>
                  <Input id="rate" type="number" defaultValue={60} />
                </Field>
                <Field>
                  <FieldLabel htmlFor="agent-card">Agent card URL</FieldLabel>
                  <Input
                    id="agent-card"
                    defaultValue="https://concierge.cinnamon.demo/.well-known/agent-card.json"
                  />
                </Field>
              </div>
            </FieldGroup>
          </CardContent>
          <CardFooter className="gap-2">
            {application === "pending" ? (
              <>
                <Button
                  size="lg"
                  disabled={granted.length === 0}
                  onClick={() => setApplication("approved")}
                >
                  Approve with ticked access
                </Button>
                <Button size="lg" variant="outline" onClick={() => setApplication("rejected")}>
                  Reject
                </Button>
              </>
            ) : (
              <p role="status" className="font-semibold text-primary">
                {application === "approved"
                  ? `Approved with ${granted.length} of 3 services. Cinnamon Life can create agent keys now.`
                  : "Rejected. Cinnamon Life has been told why."}
              </p>
            )}
          </CardFooter>
        </Card>

        <SectionCard
          title="AI summary"
          action={<Badge variant="secondary">Advice only</Badge>}
          className="self-start"
        >
          <p className="pb-2 leading-relaxed text-foreground">
            A Colombo hotel building travel packages for its guests. The requested services match
            that use. It asks to book for guests only, not to resell. ETA access returns outcomes,
            never records.
          </p>
          <KeyValueList
            items={[
              { label: "Suggested rate limit", value: "60 / min" },
              { label: "Business registration", value: "Matched", tone: "primary" },
              { label: "Risk note", value: "None found" },
            ]}
          />
        </SectionCard>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Active partners</CardTitle>
          <CardDescription>
            Switching access off blocks the partner's next call and ends its open consents.
          </CardDescription>
          <CardAction>
            <Note>Demo data</Note>
          </CardAction>
        </CardHeader>
        <CardContent>
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>Partner</TableHead>
                <TableHead>Access</TableHead>
                <TableHead className="text-right">Calls today</TableHead>
                <TableHead className="text-right">Fees this month</TableHead>
                <TableHead className="text-right">Access on</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {partners.map((partner) => (
                <TableRow key={partner.name}>
                  <TableCell className="text-foreground">{partner.name}</TableCell>
                  <TableCell>{partner.access}</TableCell>
                  <TableCell className="text-right">{partner.calls}</TableCell>
                  <TableCell className="text-right">{partner.fees}</TableCell>
                  <TableCell className="text-right">
                    <label
                      className={cn(
                        "inline-flex items-center gap-2",
                        !partner.active && "text-destructive",
                      )}
                    >
                      <Switch
                        checked={partner.active}
                        onCheckedChange={(active) => setAccess(partner.name, active)}
                        aria-label={`${partner.name} access`}
                      />
                      {partner.active ? "On" : "Revoked"}
                    </label>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
