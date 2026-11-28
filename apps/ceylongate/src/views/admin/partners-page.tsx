import { useState, type FormEvent } from "react";
import { DataSourceBadge } from "@/components/data-source-badge";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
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
import type { Application } from "@/lib/api";
import {
  useApplications,
  useApproveApplication,
  usePartnerAccess,
  usePartners,
  useRejectApplication,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

const SCOPE_PURPOSES: Record<string, string> = {
  "railways:read": "Search Sri Lanka Railways trains and seat availability",
  "railways:book": "Book and cancel railway seats for guests with consent",
  "wildlife:read": "Read live Yala park status and safari slot availability",
  "wildlife:book": "Book and cancel safari permits for guests with consent",
  "immigration:eta.submit": "Submit ETA applications via the Sovereign Agent (outcome only)",
  "wildlife:group.request": "Submit group safari permit requests to park wardens",
};

function ApplicationReview({ application }: { application: Application }) {
  const [granted, setGranted] = useState<string[]>(
    application.ai_summary.suggested_scopes ?? application.requested_scopes,
  );
  const [rateLimit, setRateLimit] = useState(
    String(application.ai_summary.suggested_rate_limit ?? 60),
  );
  const [agentCardUrl, setAgentCardUrl] = useState(application.agent_card_url ?? "");
  const [rejecting, setRejecting] = useState(false);
  const [rejectNote, setRejectNote] = useState("");

  const approveApp = useApproveApplication();
  const rejectApp = useRejectApplication();

  function toggleScope(scope: string, checked: boolean) {
    setGranted((current) =>
      checked ? [...current, scope] : current.filter((item) => item !== scope),
    );
  }

  function handleApprove(event: FormEvent) {
    event.preventDefault();
    if (granted.length === 0) return;
    approveApp.mutate({
      id: application.id,
      scopes: granted,
      rate_limit_per_min: Math.max(1, Number(rateLimit) || 60),
      agent_card_url: agentCardUrl.trim() || undefined,
    });
  }

  function handleReject(event: FormEvent) {
    event.preventDefault();
    if (rejectNote.trim().length < 3) return;
    rejectApp.mutate({ id: application.id, note: rejectNote.trim() });
  }

  const error = approveApp.error ?? rejectApp.error;

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <Card>
        <CardHeader>
          <CardTitle>Requested access · {application.partner_name}</CardTitle>
          <CardDescription>
            Contact: {application.contact} · {application.purpose}
          </CardDescription>
        </CardHeader>
        <form onSubmit={handleApprove} className="contents">
          <CardContent>
            <FieldGroup>
              {error && (
                <Alert variant="destructive">
                  <AlertDescription>{error.message}</AlertDescription>
                </Alert>
              )}
              <FieldSet>
                <FieldLegend variant="label" className="sr-only">
                  Requested access
                </FieldLegend>
                {application.requested_scopes.map((scope) => (
                  <Field key={scope} orientation="horizontal">
                    <Checkbox
                      id={`scope-${scope}`}
                      checked={granted.includes(scope)}
                      onCheckedChange={(checked) => toggleScope(scope, Boolean(checked))}
                    />
                    <FieldContent>
                      <FieldLabel htmlFor={`scope-${scope}`}>{scope}</FieldLabel>
                      <FieldDescription>
                        {SCOPE_PURPOSES[scope] ?? "Requested partner scope"}
                      </FieldDescription>
                    </FieldContent>
                  </Field>
                ))}
              </FieldSet>
              <div className="grid gap-4 sm:grid-cols-[160px_1fr]">
                <Field>
                  <FieldLabel htmlFor="rate">Rate limit (per minute)</FieldLabel>
                  <Input
                    id="rate"
                    name="rate_limit_per_min"
                    type="number"
                    min={1}
                    max={6000}
                    required
                    value={rateLimit}
                    onChange={(event) => setRateLimit(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="agent-card">Agent card URL</FieldLabel>
                  <Input
                    id="agent-card"
                    name="agent_card_url"
                    type="url"
                    autoCorrect="off"
                    autoCapitalize="none"
                    spellCheck={false}
                    value={agentCardUrl}
                    onChange={(event) => setAgentCardUrl(event.target.value)}
                  />
                </Field>
              </div>
            </FieldGroup>
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <Button
              type="submit"
              size="lg"
              disabled={granted.length === 0 || approveApp.isPending || rejectApp.isPending}
            >
              {approveApp.isPending ? "Approving…" : "Approve with ticked access"}
            </Button>
            <Button
              type="button"
              size="lg"
              variant="outline"
              disabled={approveApp.isPending || rejectApp.isPending}
              onClick={() => setRejecting((open) => !open)}
            >
              Reject
            </Button>
          </CardFooter>
        </form>
        {rejecting && (
          <form onSubmit={handleReject} className="border-t px-6 py-4">
            <FieldGroup className="gap-3">
              <Field>
                <FieldLabel htmlFor="reject-note">Reason for rejection</FieldLabel>
                <Input
                  id="reject-note"
                  name="note"
                  required
                  minLength={3}
                  value={rejectNote}
                  onChange={(event) => setRejectNote(event.target.value)}
                  placeholder="Explain why this application is declined"
                />
              </Field>
              <div className="flex gap-2">
                <Button type="submit" variant="destructive" disabled={rejectApp.isPending}>
                  {rejectApp.isPending ? "Rejecting…" : "Confirm rejection"}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setRejecting(false)}>
                  Cancel
                </Button>
              </div>
            </FieldGroup>
          </form>
        )}
      </Card>

      <SectionCard
        title="AI summary"
        action={<Badge variant="secondary">Advice only</Badge>}
        className="self-start"
      >
        <p className="pb-2 leading-relaxed text-foreground">
          {application.ai_summary.summary ?? application.purpose}
        </p>
        <KeyValueList
          items={[
            {
              label: "Suggested rate limit",
              value: `${application.ai_summary.suggested_rate_limit ?? 60} / min`,
            },
            {
              label: "Source",
              value:
                application.ai_summary.source === "model" ? "Government model" : "Rule summary",
            },
            {
              label: "Risk notes",
              value:
                application.ai_summary.risk_notes && application.ai_summary.risk_notes.length > 0
                  ? application.ai_summary.risk_notes.join(" · ")
                  : "None found",
            },
          ]}
        />
      </SectionCard>
    </div>
  );
}

export function PartnersPage() {
  const applications = useApplications();
  const partners = usePartners();
  const partnerAccess = usePartnerAccess();
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null);

  const pendingApps = applications.data ?? [];
  const currentApp =
    pendingApps.find((item) => item.id === selectedAppId) ?? pendingApps[0] ?? null;

  return (
    <AdminPortal>
      <PageHeader
        eyebrow="Partner onboarding"
        title={
          currentApp
            ? `${currentApp.partner_name} wants to use ${currentApp.requested_scopes.length} scopes`
            : "Partner organisations and access"
        }
        description="You decide which services a partner may use and how often. You can switch any partner off at once."
        action={<DataSourceBadge live={Boolean(partners.data)} />}
      />

      {pendingApps.length > 1 && (
        <div className="flex flex-wrap gap-2">
          {pendingApps.map((app) => (
            <Button
              key={app.id}
              type="button"
              variant={app.id === currentApp?.id ? "secondary" : "outline"}
              size="sm"
              onClick={() => setSelectedAppId(app.id)}
            >
              {app.partner_name}
            </Button>
          ))}
        </div>
      )}

      {currentApp ? (
        <ApplicationReview key={currentApp.id} application={currentApp} />
      ) : (
        <Card>
          <CardHeader>
            <CardTitle>Pending applications</CardTitle>
          </CardHeader>
          <CardContent>
            <Note>
              {applications.isPending
                ? "Loading partner applications…"
                : "No pending partner applications right now."}
            </Note>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Registered partners</CardTitle>
          <CardDescription>
            Switching access off blocks the partner's next call and ends its open consents.
          </CardDescription>
          <CardAction>
            <DataSourceBadge live={Boolean(partners.data)} />
          </CardAction>
        </CardHeader>
        <CardContent>
          {partnerAccess.error && (
            <Alert variant="destructive" className="mb-4">
              <AlertTitle>Update failed</AlertTitle>
              <AlertDescription>{partnerAccess.error.message}</AlertDescription>
            </Alert>
          )}
          {(partners.data?.length ?? 0) > 0 ? (
            <Table className="min-w-170">
              <TableHeader>
                <TableRow>
                  <TableHead>Partner</TableHead>
                  <TableHead>Access</TableHead>
                  <TableHead className="text-right">Calls today</TableHead>
                  <TableHead className="text-right">Fees this month</TableHead>
                  <TableHead className="text-right">Access</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {partners.data?.map((partner) => {
                  const active = partner.status === "active";
                  const pending = partner.status === "pending";
                  return (
                    <TableRow key={partner.id}>
                      <TableCell className="text-foreground">{partner.name}</TableCell>
                      <TableCell className="whitespace-normal">
                        {partner.scopes.length > 0 ? partner.scopes.join(" · ") : "None yet"}
                      </TableCell>
                      <TableCell className="text-right">{partner.calls_today}</TableCell>
                      <TableCell className="text-right">
                        LKR {partner.fees_month_lkr.toLocaleString()}
                      </TableCell>
                      <TableCell className="text-right">
                        {pending ? (
                          <Badge variant="outline">Pending approval</Badge>
                        ) : (
                          <label
                            className={cn(
                              "inline-flex items-center gap-2",
                              !active && "text-destructive",
                            )}
                          >
                            <Switch
                              checked={active}
                              disabled={partnerAccess.isPending}
                              onCheckedChange={(checked) =>
                                partnerAccess.mutate({
                                  id: partner.id,
                                  action: checked ? "reinstate" : "revoke",
                                })
                              }
                              aria-label={`${partner.name} access`}
                            />
                            {active ? "On" : "Revoked"}
                          </label>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          ) : (
            <Note>{partners.isPending ? "Loading partners…" : "No partners registered."}</Note>
          )}
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
