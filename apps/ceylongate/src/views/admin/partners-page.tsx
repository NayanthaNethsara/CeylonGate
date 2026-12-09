import { useState, type FormEvent } from "react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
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
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import {
  useApplications,
  useApproveApplication,
  usePartnerAccess,
  usePartners,
  useRejectApplication,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { AdminPortal } from "@/views/admin/admin-portal";

const SCOPE_PURPOSE_KEYS: Record<string, TranslationKey> = {
  "railways:read": "admin.partners.scopeRailwaysRead",
  "railways:book": "admin.partners.scopeRailwaysBook",
  "wildlife:read": "admin.partners.scopeWildlifeRead",
  "wildlife:book": "admin.partners.scopeWildlifeBook",
  "immigration:eta.submit": "admin.partners.scopeEtaSubmit",
  "wildlife:group.request": "admin.partners.scopeGroupSafari",
};

function ApplicationReview({ application }: { application: Application }) {
  const { t, localizeApiError } = useI18n();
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
          <CardTitle>
            {t("admin.partners.requestedAccessTitle", { name: application.partner_name })}
          </CardTitle>
          <CardDescription>
            {t("admin.partners.contactPurpose", {
              contact: application.contact,
              purpose: application.purpose,
            })}
          </CardDescription>
        </CardHeader>
        <form onSubmit={handleApprove} className="contents">
          <CardContent>
            <FieldGroup>
              {error && (
                <Alert variant="destructive">
                  <AlertDescription>{localizeApiError(error)}</AlertDescription>
                </Alert>
              )}
              <FieldSet>
                <FieldLegend variant="label" className="sr-only">
                  {t("admin.partners.requestedAccessLegend")}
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
                        {SCOPE_PURPOSE_KEYS[scope]
                          ? t(SCOPE_PURPOSE_KEYS[scope])
                          : t("admin.partners.defaultScopePurpose")}
                      </FieldDescription>
                    </FieldContent>
                  </Field>
                ))}
              </FieldSet>
              <div className="grid gap-4 sm:grid-cols-[160px_1fr]">
                <Field>
                  <FieldLabel htmlFor="rate">{t("admin.partners.rateLimitLabel")}</FieldLabel>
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
                  <FieldLabel htmlFor="agent-card">{t("admin.partners.agentCardLabel")}</FieldLabel>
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
              {approveApp.isPending
                ? t("admin.partners.approving")
                : t("admin.partners.approveWithAccess")}
            </Button>
            <Button
              type="button"
              size="lg"
              variant="outline"
              disabled={approveApp.isPending || rejectApp.isPending}
              onClick={() => setRejecting((open) => !open)}
            >
              {t("staff.workbench.optReject")}
            </Button>
          </CardFooter>
        </form>
        {rejecting && (
          <form onSubmit={handleReject} className="border-t px-6 py-4">
            <FieldGroup className="gap-3">
              <Field>
                <FieldLabel htmlFor="reject-note">
                  {t("admin.partners.rejectReasonLabel")}
                </FieldLabel>
                <Input
                  id="reject-note"
                  name="note"
                  required
                  minLength={3}
                  value={rejectNote}
                  onChange={(event) => setRejectNote(event.target.value)}
                  placeholder={t("admin.partners.rejectReasonPlaceholder")}
                />
              </Field>
              <div className="flex gap-2">
                <Button type="submit" variant="destructive" disabled={rejectApp.isPending}>
                  {rejectApp.isPending
                    ? t("admin.partners.rejecting")
                    : t("admin.partners.confirmRejection")}
                </Button>
                <Button type="button" variant="ghost" onClick={() => setRejecting(false)}>
                  {t("staff.park.cancel")}
                </Button>
              </div>
            </FieldGroup>
          </form>
        )}
      </Card>

      <SectionCard
        title={t("admin.partners.aiSummary")}
        action={<Badge variant="secondary">{t("staff.workbench.adviceOnly")}</Badge>}
        className="self-start"
      >
        <p className="pb-2 leading-relaxed text-foreground">
          {application.ai_summary.summary ?? application.purpose}
        </p>
        <KeyValueList
          items={[
            {
              label: t("admin.partners.suggestedRateLimit"),
              value: t("admin.partners.perMin", {
                limit: application.ai_summary.suggested_rate_limit ?? 60,
              }),
            },
            {
              label: t("admin.partners.source"),
              value:
                application.ai_summary.source === "model"
                  ? t("staff.command.govModel")
                  : t("admin.partners.ruleSummary"),
            },
            {
              label: t("admin.partners.riskNotes"),
              value:
                application.ai_summary.risk_notes && application.ai_summary.risk_notes.length > 0
                  ? application.ai_summary.risk_notes.join(" · ")
                  : t("admin.partners.noneFound"),
            },
          ]}
        />
      </SectionCard>
    </div>
  );
}

export function PartnersPage() {
  const { t, formatCurrency, localizeApiError } = useI18n();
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
        eyebrow={t("admin.partners.eyebrow")}
        title={
          currentApp
            ? t("admin.partners.titleWithApp", {
                name: currentApp.partner_name,
                count: currentApp.requested_scopes.length,
              })
            : t("admin.partners.titleDefault")
        }
        description={t("admin.partners.description")}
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
            <CardTitle>{t("admin.partners.pendingApps")}</CardTitle>
          </CardHeader>
          <CardContent>
            <Note>
              {applications.isPending
                ? t("admin.partners.loadingApps")
                : t("admin.partners.noPendingApps")}
            </Note>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>{t("admin.partners.registeredPartners")}</CardTitle>
          <CardDescription>{t("admin.partners.registeredDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          {partnerAccess.error && (
            <Alert variant="destructive" className="mb-4">
              <AlertTitle>{t("admin.partners.updateFailed")}</AlertTitle>
              <AlertDescription>{localizeApiError(partnerAccess.error)}</AlertDescription>
            </Alert>
          )}
          {(partners.data?.length ?? 0) > 0 ? (
            <Table className="min-w-170">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.partners.colPartner")}</TableHead>
                  <TableHead>{t("admin.partners.colScopes")}</TableHead>
                  <TableHead className="text-right">{t("admin.partners.colRateLimit")}</TableHead>
                  <TableHead className="text-right">{t("admin.partners.colCallsToday")}</TableHead>
                  <TableHead className="text-right">{t("admin.partners.colFeesMonth")}</TableHead>
                  <TableHead className="text-right">{t("admin.partners.colAccess")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {partners.data?.map((partner) => {
                  const active = partner.status === "active";
                  const pending = partner.status === "pending";
                  return (
                    <TableRow key={partner.id}>
                      <TableCell className="font-medium text-foreground">{partner.name}</TableCell>
                      <TableCell className="font-mono text-xs whitespace-normal">
                        {partner.scopes.length > 0
                          ? partner.scopes.join(" · ")
                          : t("admin.partners.noneYet")}
                      </TableCell>
                      <TableCell className="text-right whitespace-nowrap tabular-nums">
                        {t("admin.partners.perMinute", { count: partner.rate_limit_per_min })}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {partner.calls_today}
                      </TableCell>
                      <TableCell className="text-right tabular-nums">
                        {formatCurrency(partner.fees_month_lkr)}
                      </TableCell>
                      <TableCell className="text-right">
                        {pending ? (
                          <Badge variant="outline">{t("admin.partners.pendingApproval")}</Badge>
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
                              aria-label={t("admin.partners.toggleAria", { name: partner.name })}
                            />
                            {active ? t("admin.partners.on") : t("admin.partners.revoked")}
                          </label>
                        )}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {partners.isPending
                ? t("admin.partners.loadingPartners")
                : t("admin.partners.noPartners")}
            </Note>
          )}
        </CardContent>
      </Card>
    </AdminPortal>
  );
}
