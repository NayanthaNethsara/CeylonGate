import { useState } from "react";
import { UnderlineField } from "@/components/field";
import { Eyebrow, Note, PageIntro, Row, Tag } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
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
      <PageIntro
        eyebrow="Partner onboarding"
        title="Cinnamon Life wants to use three services"
        description="You decide which services a partner may use and how often. You can switch any partner off at once."
      />

      <section aria-label="Application" className="flex flex-wrap gap-10">
        <div className="flex min-w-0 flex-[3_1_420px] flex-col gap-4">
          <Eyebrow>Requested access · tick what to grant</Eyebrow>
          <div className="flex flex-col border-t">
            {requestedScopes.map((item) => (
              <label
                key={item.scope}
                className="flex min-h-13 flex-wrap items-center gap-x-3.5 gap-y-1 border-b py-2"
              >
                <Checkbox
                  checked={granted.includes(item.scope)}
                  onCheckedChange={(checked) => toggleScope(item.scope, checked)}
                  disabled={application !== "pending"}
                />
                <span className="min-w-[200px] font-mono text-[13px] text-foreground">
                  {item.scope}
                </span>
                <span className="text-sm">{item.purpose}</span>
              </label>
            ))}
          </div>
          <div className="flex flex-wrap gap-6">
            <div className="w-40">
              <UnderlineField
                id="rate"
                label="Rate limit (requests per minute)"
                type="number"
                defaultValue={60}
              />
            </div>
            <div className="w-[420px] max-w-full">
              <UnderlineField
                id="agent-card"
                label="Agent card URL"
                defaultValue="https://concierge.cinnamon.demo/.well-known/agent-card.json"
                className="font-mono text-[13px]"
              />
            </div>
          </div>
          {application === "pending" ? (
            <div className="flex flex-wrap gap-2.5 pt-1">
              <Button disabled={granted.length === 0} onClick={() => setApplication("approved")}>
                Approve with ticked access
              </Button>
              <Button variant="outline" onClick={() => setApplication("rejected")}>
                Reject
              </Button>
            </div>
          ) : (
            <p role="status" className="text-[15px] font-semibold text-primary">
              {application === "approved"
                ? `Approved with ${granted.length} of 3 services. Cinnamon Life can create agent keys now.`
                : "Rejected. Cinnamon Life has been told why."}
            </p>
          )}
        </div>

        <div className="flex min-w-0 flex-[2_1_280px] flex-col gap-3">
          <Tag>AI summary · advice only</Tag>
          <p className="text-[15px] leading-relaxed text-foreground">
            A Colombo hotel building travel packages for its guests. The requested services match
            that use. It asks to book for guests only, not to resell. ETA access returns outcomes,
            never records.
          </p>
          <div className="flex flex-col border-t">
            <Row>
              <span>Suggested rate limit</span>
              <span className="text-foreground">60 / min</span>
            </Row>
            <Row>
              <span>Business registration</span>
              <span className="font-semibold text-primary">Matched</span>
            </Row>
            <Row>
              <span>Risk note</span>
              <span className="text-foreground">None found</span>
            </Row>
          </div>
        </div>
      </section>

      <section aria-label="Active partners" className="flex flex-col gap-2.5">
        <Eyebrow>Active partners</Eyebrow>
        <Table className="min-w-[760px]">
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
                <TableCell className="font-mono text-xs">{partner.access}</TableCell>
                <TableCell className="text-right">{partner.calls}</TableCell>
                <TableCell className="text-right">{partner.fees}</TableCell>
                <TableCell className="text-right">
                  <label
                    className={cn(
                      "inline-flex min-h-11 items-center gap-2",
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
        <Note>
          Switching access off blocks the partner's next call and ends its open consents. Demo data.
        </Note>
      </section>
    </AdminPortal>
  );
}
