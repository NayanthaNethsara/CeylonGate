import { useState } from "react";
import { Bar, BarChart, CartesianGrid, XAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { ImpactPanel } from "@/components/impact-panel";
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
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useI18n } from "@/lib/i18n/context";
import {
  useAssistedReviews,
  useAudit,
  useAuditorImpact,
  useAuditorMetrics,
  useAuditTrace,
  useConsentLog,
  useExportAuditBundle,
  useLiveTasks,
  useOverrides,
  useRecords,
  useRefusals,
  useVerify,
} from "@/lib/queries";
import { AdminPortal } from "@/views/admin/admin-portal";

export function OversightPage() {
  const { t, formatDate, formatTime, formatCurrency, formatStatus, localizeApiError } = useI18n();
  const todayLabel = formatDate(new Date().toISOString());
  const [period, setPeriod] = useState("today");
  const [selectedTraceId, setSelectedTraceId] = useState<string | null>(null);
  const metrics = useAuditorMetrics(period);
  const impact = useAuditorImpact();
  const audit = useAudit();
  const refusals = useRefusals();
  const verify = useVerify();
  const auditTrace = useAuditTrace(selectedTraceId);
  const exportBundle = useExportAuditBundle();
  const consents = useConsentLog();
  const overrides = useOverrides();
  const liveTasks = useLiveTasks();
  const records = useRecords();
  const assistedReviews = useAssistedReviews();

  const periods = [
    { value: "today", label: t("admin.oversight.periodToday") },
    { value: "week", label: t("admin.oversight.periodWeek") },
    { value: "month", label: t("admin.oversight.periodMonth") },
  ];

  const trafficConfig = {
    partner: { label: t("admin.oversight.partnersPaid"), color: "var(--chart-1)" },
    citizen: { label: t("admin.oversight.citizensFree"), color: "var(--chart-2)" },
  } satisfies ChartConfig;

  function handleExportBundle() {
    exportBundle.mutate(undefined, {
      onSuccess: (payload) => {
        const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = `ceylongate-audit-bundle-${new Date().toISOString().slice(0, 10)}.json`;
        link.click();
        URL.revokeObjectURL(url);
      },
    });
  }

  const m = metrics.data;
  const overrideRate =
    m && m.cases.officer_decisions > 0
      ? `${Math.round((m.cases.overrides / m.cases.officer_decisions) * 100)}%`
      : "0%";

  const hourlyData = (m?.traffic_by_hour ?? []).map((entry) => ({
    hour: String(entry.hour).padStart(2, "0"),
    partner: entry.partner,
    citizen: entry.citizen,
  }));

  const serviceRevenue = Object.entries(m?.revenue_by_service ?? {}).map(([service, amount]) => ({
    label: service,
    value: formatCurrency(amount),
  }));

  return (
    <AdminPortal live>
      <PageHeader
        eyebrow={t("admin.oversight.eyebrow", { date: todayLabel })}
        title={t("admin.oversight.title")}
        action={
          <ChoiceToggle
            label={t("admin.oversight.periodLabel")}
            choices={periods}
            value={period}
            onChange={setPeriod}
          />
        }
      />

      <StatRow
        stats={[
          {
            value: formatCurrency(m?.revenue_lkr ?? 0),
            label: t("admin.oversight.statRevenue"),
            tone: "primary",
          },
          {
            value: (m?.partner_calls ?? 0).toLocaleString(),
            label: t("admin.oversight.statPartnerCalls"),
          },
          {
            value: (m?.citizen_requests ?? 0).toLocaleString(),
            label: t("admin.oversight.statCitizenRequests"),
          },
          {
            value: String(m?.cases.awaiting_officer ?? 0),
            label: t("admin.oversight.statCasesWaiting"),
          },
          { value: overrideRate, label: t("admin.oversight.statOverrides") },
        ]}
      />

      <SectionCard
        title={t("impact.sectionTitle")}
        description={t("impact.description", { min: impact.data?.min_count ?? 5 })}
      >
        <ImpactPanel data={impact.data} isPending={impact.isPending} error={impact.error} />
      </SectionCard>

      <SectionCard title={t("admin.oversight.requestsByHour")} description="Asia/Colombo">
        {hourlyData.length > 0 ? (
          <ChartContainer config={trafficConfig} className="aspect-auto h-60 w-full">
            <BarChart data={hourlyData} margin={{ top: 8, right: 8, left: 8 }}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="hour" tickLine={false} axisLine={false} />
              <ChartTooltip content={<ChartTooltipContent />} />
              <ChartLegend content={<ChartLegendContent />} />
              <Bar dataKey="partner" fill="var(--color-partner)" isAnimationActive={false} />
              <Bar dataKey="citizen" fill="var(--color-citizen)" isAnimationActive={false} />
            </BarChart>
          </ChartContainer>
        ) : (
          <Note>
            {metrics.isPending
              ? t("admin.oversight.loadingMetrics")
              : t("admin.oversight.metricsUnavailable")}
          </Note>
        )}
      </SectionCard>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <SectionCard
          title={t("admin.oversight.revenueByService")}
          description={t("admin.oversight.citizenZeroFee")}
        >
          {serviceRevenue.length > 0 ? (
            <KeyValueList items={serviceRevenue} />
          ) : (
            <Note>{t("admin.oversight.noRevenue")}</Note>
          )}
        </SectionCard>

        <Card id="ai">
          <CardHeader>
            <CardTitle>{t("admin.oversight.officerVsAi")}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            <KeyValueList
              items={[
                {
                  label: t("admin.oversight.agreedWithAdvice"),
                  value: String((m?.cases.officer_decisions ?? 0) - (m?.cases.overrides ?? 0)),
                },
                {
                  label: t("admin.oversight.overrodeAdvice"),
                  value: String(m?.cases.overrides ?? 0),
                  tone: (m?.cases.overrides ?? 0) > 0 ? "problem" : "default",
                },
                {
                  label: t("admin.oversight.approvedByPolicy"),
                  value: String(m?.cases.auto_approved_today ?? 0),
                },
              ]}
            />
            {(overrides.data?.length ?? 0) > 0 && (
              <ItemGroup className="gap-2">
                {overrides.data?.map((item) => (
                  <Item key={item.id} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>
                        {item.id} · {item.partner_name}
                      </ItemTitle>
                      <ItemDescription>
                        {t("admin.oversight.aiAdvised", {
                          rec: item.recommendation ?? "review",
                          state: formatStatus(item.state),
                        })}
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                ))}
              </ItemGroup>
            )}
          </CardContent>
        </Card>

        <Card id="audit">
          <CardHeader>
            <CardTitle>{t("admin.oversight.auditChain")}</CardTitle>
            <CardDescription>
              {t("admin.oversight.entriesCount", { count: verify.data?.entries ?? 0 })}
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-2">
            {verify.data ? (
              <>
                <span
                  className={
                    verify.data.ok
                      ? "text-base font-semibold text-primary"
                      : "text-base font-semibold text-destructive"
                  }
                >
                  {verify.data.ok
                    ? t("admin.oversight.verifiedNoBreaks")
                    : t("admin.oversight.chainBrokenAt", {
                        seq: verify.data.first_broken_seq ?? 0,
                      })}
                </span>
                <KeyValueList
                  items={[
                    {
                      label: t("admin.oversight.latestHash"),
                      value: `${verify.data.last_hash.slice(0, 12)}…`,
                      mono: true,
                    },
                  ]}
                />
              </>
            ) : (
              <Note>
                {verify.isPending
                  ? t("admin.oversight.verifyingChain")
                  : t("admin.oversight.verificationUnavailable")}
              </Note>
            )}
          </CardContent>
          <CardFooter className="flex-wrap gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={verify.isFetching}
              onClick={() => void verify.refetch()}
            >
              {verify.isFetching
                ? t("admin.oversight.verifying")
                : t("admin.oversight.verifyAgain")}
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={exportBundle.isPending}
              onClick={handleExportBundle}
            >
              {exportBundle.isPending
                ? t("admin.oversight.exporting")
                : t("admin.oversight.exportSignedBundle")}
            </Button>
          </CardFooter>
        </Card>
      </div>

      <SectionCard title={t("admin.oversight.delegatedTasksNow")}>
        {(liveTasks.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {liveTasks.data?.map((task) => (
              <Item key={task.id} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {task.id} · {task.skill}
                  </ItemTitle>
                  <ItemDescription>
                    {task.partner_name} · {formatStatus(task.state)} ·{" "}
                    {t("admin.oversight.travellersCount", { count: task.travellers })}
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Badge variant="outline">{formatStatus(task.state)}</Badge>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>{t("admin.oversight.noOpenTasks")}</Note>
        )}
      </SectionCard>

      <Card id="consents">
        <CardHeader>
          <CardTitle>{t("admin.oversight.consentLog")}</CardTitle>
          <CardDescription>{t("admin.oversight.consentLogDesc")}</CardDescription>
        </CardHeader>
        <CardContent>
          {(consents.data?.length ?? 0) > 0 ? (
            <Table className="min-w-170">
              <TableHeader>
                <TableRow>
                  <TableHead>{t("admin.oversight.colTime")}</TableHead>
                  <TableHead>{t("admin.oversight.colPersonHashed")}</TableHead>
                  <TableHead>{t("admin.partners.colPartner")}</TableHead>
                  <TableHead>{t("admin.oversight.colAllowed")}</TableHead>
                  <TableHead>{t("admin.staff.colStatus")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {consents.data?.map((consent) => (
                  <TableRow key={consent.id}>
                    <TableCell className="tabular-nums">{formatTime(consent.created_at)}</TableCell>
                    <TableCell className="font-mono text-xs">
                      {consent.user_ref.slice(0, 12)}…
                    </TableCell>
                    <TableCell className="text-foreground">{consent.partner_name}</TableCell>
                    <TableCell className="whitespace-normal">{consent.items.join(" · ")}</TableCell>
                    <TableCell>
                      <Badge variant={consent.status === "in_use" ? "secondary" : "destructive"}>
                        {formatStatus(consent.status)}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <Note>
              {consents.isPending
                ? t("admin.oversight.loadingConsents")
                : t("admin.oversight.noConsents")}
            </Note>
          )}
        </CardContent>
      </Card>

      <SectionCard
        title={t("admin.oversight.auditLog")}
        description={t("admin.oversight.auditLogDesc")}
      >
        {(audit.data?.length ?? 0) > 0 ? (
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>{t("admin.oversight.colTime")}</TableHead>
                <TableHead>{t("admin.oversight.colActor")}</TableHead>
                <TableHead>{t("admin.oversight.colAction")}</TableHead>
                <TableHead>{t("admin.oversight.colResult")}</TableHead>
                <TableHead className="text-right">{t("admin.oversight.colTrace")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {audit.data?.map((entry) => (
                <TableRow key={entry.seq}>
                  <TableCell className="tabular-nums">{formatTime(entry.ts)}</TableCell>
                  <TableCell className="font-mono text-xs">
                    {entry.actor_type} · {entry.actor_id}
                  </TableCell>
                  <TableCell className="text-foreground">
                    {entry.action} · {entry.resource}
                  </TableCell>
                  <TableCell>
                    <Badge variant={entry.outcome === "allowed" ? "secondary" : "destructive"}>
                      {formatStatus(entry.outcome)}
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    {entry.trace_id ? (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        onClick={() => setSelectedTraceId(entry.trace_id)}
                      >
                        {t("admin.oversight.inspectTrace")}
                      </Button>
                    ) : (
                      "—"
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {audit.isPending ? t("admin.oversight.loadingAudit") : t("admin.oversight.noAudit")}
          </Note>
        )}
      </SectionCard>

      <SectionCard
        title={t("admin.oversight.issuedRecords")}
        description={t("admin.oversight.issuedRecordsDesc")}
      >
        {(records.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {records.data?.map((booking) => (
              <Item key={booking.id} variant="outline" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {booking.service} · {booking.sandbox_ref} ({formatStatus(booking.status)})
                  </ItemTitle>
                  <ItemDescription>
                    {t("admin.oversight.recordDetail", {
                      target: booking.target,
                      date: formatDate(booking.service_date),
                      units: booking.units,
                      channel: booking.channel,
                    })}
                  </ItemDescription>
                </ItemContent>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {records.isPending
              ? t("admin.oversight.loadingRecords")
              : t("admin.oversight.noRecords")}
          </Note>
        )}
      </SectionCard>

      <SectionCard
        title={t("admin.oversight.assistedReviews")}
        description={t("admin.oversight.assistedReviewsDesc")}
      >
        {(assistedReviews.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {assistedReviews.data?.map((item) => (
              <Item key={item.id} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {item.staff_name} · {item.citizen_name}
                  </ItemTitle>
                  <ItemDescription>
                    {item.office_id} · {item.in_person_reason ?? "—"} ·{" "}
                    {t("admin.oversight.assistedReceipts", { count: item.receipt_count })}
                  </ItemDescription>
                </ItemContent>
                <ItemActions className="gap-2">
                  <Badge variant="outline">{formatStatus(item.status)}</Badge>
                  <Note>{formatTime(item.created_at)}</Note>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {assistedReviews.isPending
              ? t("admin.oversight.loadingAssistedReviews")
              : t("admin.oversight.noAssistedReviews")}
          </Note>
        )}
      </SectionCard>

      <SectionCard
        title={t("admin.oversight.refusedCalls")}
        description={m ? t("admin.oversight.refusedCount", { count: m.refused_calls }) : undefined}
      >
        {(refusals.data?.length ?? 0) > 0 ? (
          <ItemGroup className="gap-2">
            {refusals.data?.map((call) => (
              <Item key={call.seq} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle className="text-destructive">{formatStatus(call.outcome)}</ItemTitle>
                  <ItemDescription>
                    {call.actor_id} · {call.action} · {call.resource}
                  </ItemDescription>
                </ItemContent>
                <ItemActions className="gap-2">
                  <Note>{formatTime(call.ts)}</Note>
                  {call.trace_id && (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedTraceId(call.trace_id)}
                    >
                      {t("admin.oversight.inspectTrace")}
                    </Button>
                  )}
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>{t("admin.oversight.noRefusedCalls")}</Note>
        )}
      </SectionCard>

      <Sheet
        open={Boolean(selectedTraceId)}
        onOpenChange={(open) => {
          if (!open) setSelectedTraceId(null);
        }}
      >
        <SheetContent side="right" className="overflow-y-auto sm:max-w-lg">
          <SheetHeader>
            <SheetTitle>{t("admin.oversight.pipelineTrace")}</SheetTitle>
            <SheetDescription className="font-mono break-all">
              {selectedTraceId ?? ""}
            </SheetDescription>
          </SheetHeader>
          <div className="flex flex-col gap-4 px-4 pb-6">
            {auditTrace.isPending ? (
              <Note>{t("admin.oversight.loadingTrace")}</Note>
            ) : auditTrace.isError ? (
              <Note>{localizeApiError(auditTrace.error)}</Note>
            ) : auditTrace.data ? (
              <>
                <div className="flex flex-col gap-2">
                  <span className="font-medium text-foreground">
                    {t("admin.oversight.policyPipeline")}
                  </span>
                  <div className="grid grid-cols-2 gap-1.5">
                    {auditTrace.data.pipeline_steps.map((item) => (
                      <div
                        key={item.step}
                        className="flex items-center justify-between border border-border/60 bg-muted/40 px-3 py-2"
                      >
                        <span className="font-mono">{item.step}</span>
                        <Badge
                          variant={
                            item.status === "failed"
                              ? "destructive"
                              : item.status === "passed"
                                ? "secondary"
                                : "outline"
                          }
                        >
                          {formatStatus(item.status)}
                        </Badge>
                      </div>
                    ))}
                  </div>
                </div>

                {auditTrace.data.meter_events.length > 0 && (
                  <KeyValueList
                    items={auditTrace.data.meter_events.map((event) => ({
                      label: `${event.action} (${event.channel})`,
                      value: formatCurrency(event.fee_lkr),
                    }))}
                  />
                )}

                {auditTrace.data.bookings.length > 0 && (
                  <KeyValueList
                    items={auditTrace.data.bookings.map((booking) => ({
                      label: `${booking.service} · ${booking.target}`,
                      value: `${booking.sandbox_ref} (${formatStatus(booking.status)})`,
                      mono: true,
                    }))}
                  />
                )}

                <div className="flex flex-col gap-2">
                  <span className="font-medium text-foreground">
                    {t("admin.oversight.auditEntries")}
                  </span>
                  <ItemGroup className="gap-2">
                    {auditTrace.data.audit_entries.map((entry) => (
                      <Item key={entry.seq} variant="muted" size="sm">
                        <ItemContent>
                          <ItemTitle>
                            #{entry.seq} · {entry.action} ({formatStatus(entry.outcome)})
                          </ItemTitle>
                          <ItemDescription>
                            {entry.actor_type}: {entry.actor_id} · {formatTime(entry.ts)}
                          </ItemDescription>
                        </ItemContent>
                      </Item>
                    ))}
                  </ItemGroup>
                </div>
              </>
            ) : null}
          </div>
        </SheetContent>
      </Sheet>
    </AdminPortal>
  );
}
