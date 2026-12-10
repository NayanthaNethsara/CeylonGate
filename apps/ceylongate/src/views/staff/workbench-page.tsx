import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader, StepIndex } from "@/components/typography";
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
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { formatColomboTime, formatRelativeDue, padIndex } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import {
  useCase,
  useCases,
  useDecideCase,
  useMe,
  useRequestInfo,
  useWorkbenchStats,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { StaffPortal } from "@/views/staff/staff-portal";

type DecisionChoice = "approve" | "reject" | "request_info" | "counter_offer";

export function WorkbenchPage() {
  const { t, formatDate, formatStatus, localizeApiError } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();
  const [filter, setFilter] = useState("awaiting_officer");
  const cases = useCases(filter === "all" ? null : "awaiting_officer");
  const stats = useWorkbenchStats();
  const staff = useMe().data?.staff;
  // Wardens decide group safaris; immigration officers decide ETA applications.
  const decidesPermits = staff?.department_id === "wildlife";

  const queueFilters = [
    { value: "awaiting_officer", label: t("staff.workbench.filterWaiting") },
    { value: "breached", label: t("staff.workbench.filterBreached") },
    { value: "all", label: t("staff.workbench.filterAll") },
  ];

  const visibleCases =
    filter === "breached"
      ? (cases.data ?? []).filter((item) => item.sla_status === "breached")
      : (cases.data ?? []);

  const paramCaseId = searchParams.get("case");
  const selectedId = paramCaseId ?? visibleCases[0]?.id ?? null;
  const detailQuery = useCase(selectedId);
  const detail = detailQuery.data;

  const [decision, setDecision] = useState<DecisionChoice>("approve");
  const [note, setNote] = useState("");
  const [question, setQuestion] = useState("");
  const [startTime, setStartTime] = useState("06:30");

  const decideCase = useDecideCase();
  const requestInfo = useRequestInfo();

  const isGroupPermit = detail?.summary.skill === "group_permit_request";
  const isWaiting = detail?.summary.state === "awaiting_officer";
  const advice = detail?.summary.recommendation ?? null;
  // Disagreeing with the AI advice is allowed, but the reason goes on the record.
  const noteRequired = advice !== null && decision !== "request_info" && decision !== advice;
  const noteMissing = noteRequired && note.trim().length === 0;
  const decisionOptions: { value: DecisionChoice; label: string }[] = isGroupPermit
    ? [
        { value: "approve", label: t("staff.workbench.optApproveStart") },
        { value: "counter_offer", label: t("staff.workbench.optCounterOffer") },
        { value: "reject", label: t("staff.workbench.optReject") },
      ]
    : [
        { value: "approve", label: t("staff.workbench.optApprove") },
        { value: "reject", label: t("staff.workbench.optReject") },
        { value: "request_info", label: t("staff.workbench.optRequestInfo") },
      ];

  function selectCase(caseId: string) {
    setSearchParams({ case: caseId });
    setNote("");
    setQuestion("");
    setDecision("approve");
    decideCase.reset();
    requestInfo.reset();
  }

  function submitDecision(event: FormEvent) {
    event.preventDefault();
    if (!detail) return;
    if (decision === "request_info") {
      requestInfo.mutate({ id: detail.summary.id, question: question.trim() });
      return;
    }
    decideCase.mutate({
      id: detail.summary.id,
      decision,
      note: note.trim() || undefined,
      start_time: decision === "counter_offer" ? startTime.trim() : undefined,
    });
  }

  function decideTraveller(token: string, travellerDecision: "approve" | "reject") {
    if (!detail) return;
    decideCase.mutate({
      id: detail.summary.id,
      decision: travellerDecision,
      note: note.trim() || undefined,
      travellers: [token],
    });
  }

  const mutationError = decideCase.error ?? requestInfo.error;
  const canDecideTravellers = isWaiting && !isGroupPermit;
  const slaBreached = stats.data?.sla_breached ?? 0;
  const slaDueSoon = stats.data?.sla_due_soon ?? 0;

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={staff ? `${staff.department} · ${staff.office}` : t("staff.work.loadingWorkspace")}
        title={t(decidesPermits ? "staff.workbench.titlePermits" : "staff.workbench.titleEta")}
        description={t(
          decidesPermits ? "staff.workbench.descriptionPermits" : "staff.workbench.descriptionEta",
        )}
      />
      {(slaBreached > 0 || slaDueSoon > 0) && (
        <Alert variant="destructive">
          <AlertTitle>{t("staff.workbench.slaTitle")}</AlertTitle>
          <AlertDescription>
            {slaBreached > 0
              ? t("staff.workbench.slaBreachedCount", { count: slaBreached })
              : t("staff.workbench.slaDueSoonCount", { count: slaDueSoon })}
            {slaBreached > 0 && slaDueSoon > 0
              ? t("staff.workbench.slaAdditionalDueSoon", { count: slaDueSoon })
              : ""}
          </AlertDescription>
        </Alert>
      )}
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card size="sm" className="self-start">
          <CardHeader>
            <CardTitle>{t("staff.workbench.caseQueue")}</CardTitle>
            <CardAction>
              <Badge>{visibleCases.length}</Badge>
            </CardAction>
            <CardDescription>
              <ChoiceToggle
                label={t("staff.workbench.queueFilter")}
                choices={queueFilters}
                value={filter}
                onChange={setFilter}
              />
            </CardDescription>
          </CardHeader>
          <CardContent>
            {visibleCases.length > 0 ? (
              <ItemGroup className="gap-2" aria-label={t("staff.workbench.caseQueue")}>
                {visibleCases.map((item) => {
                  const active = item.id === selectedId;
                  return (
                    <Item
                      key={item.id}
                      variant={active ? "outline" : "muted"}
                      size="sm"
                      render={
                        <button
                          type="button"
                          aria-current={active}
                          onClick={() => selectCase(item.id)}
                        />
                      }
                      className={cn(
                        "text-left",
                        active && "bg-primary/10 text-foreground",
                        item.state !== "awaiting_officer" && "opacity-70",
                      )}
                    >
                      <ItemContent>
                        <ItemTitle className="flex flex-wrap items-center gap-1.5">
                          <span className="font-mono text-xs">
                            {item.id} ·{" "}
                            {item.skill === "group_permit_request"
                              ? t("staff.workbench.groupBadge")
                              : t("staff.workbench.etaBadge")}
                          </span>
                          {item.sla_status === "breached" && (
                            <Badge variant="destructive">
                              {t("staff.workbench.slaBreachedBadge")}
                            </Badge>
                          )}
                          {item.sla_status === "due_soon" && (
                            <Badge variant="outline">{t("staff.workbench.slaDueSoonBadge")}</Badge>
                          )}
                        </ItemTitle>
                        <ItemDescription>
                          {item.partner_name} ·{" "}
                          {item.skill === "group_permit_request"
                            ? formatStatus(item.state)
                            : t("staff.workbench.flaggedOf", {
                                flagged: item.flagged,
                                total: item.travellers,
                              })}
                        </ItemDescription>
                        <ItemDescription>
                          {item.first_flag
                            ? `${item.first_flag} · ${formatRelativeDue(item.sla_due_at)}`
                            : formatRelativeDue(item.sla_due_at)}
                        </ItemDescription>
                      </ItemContent>
                    </Item>
                  );
                })}
              </ItemGroup>
            ) : (
              <Note>
                {cases.isPending ? t("staff.workbench.loadingCases") : t("staff.workbench.noCases")}
              </Note>
            )}
          </CardContent>
          {!decidesPermits && (
            <CardFooter>
              <Note>
                {t("staff.workbench.autoApprovedToday", {
                  count: stats.data?.auto_approved_today ?? 0,
                })}
              </Note>
            </CardFooter>
          )}
        </Card>

        {detail ? (
          <div className="flex min-w-0 flex-col gap-4">
            <Card>
              <CardHeader>
                <CardDescription>
                  {isGroupPermit
                    ? t("staff.workbench.groupHeaderDesc")
                    : t("staff.workbench.etaHeaderDesc")}
                </CardDescription>
                <CardTitle className="flex flex-wrap items-center gap-2 text-xl">
                  <span>
                    <span className="font-mono">{detail.summary.id}</span> ·{" "}
                    {detail.summary.partner_name}
                  </span>
                  {detail.summary.sla_status === "breached" && (
                    <Badge variant="destructive">{t("staff.workbench.slaBreachedBadge")}</Badge>
                  )}
                  {detail.summary.sla_status === "due_soon" && (
                    <Badge variant="outline">{t("staff.workbench.slaDueSoonBadge")}</Badge>
                  )}
                </CardTitle>
                <CardDescription>
                  {isGroupPermit
                    ? t("staff.workbench.groupSummaryLine", {
                        block: String(detail.request.block ?? ""),
                        date: String(detail.request.date ?? ""),
                        jeeps: String(detail.request.jeeps ?? ""),
                      })
                    : t("staff.workbench.etaSummaryLine", {
                        travellers: detail.summary.travellers,
                        arrival: String(detail.request.arrival_date ?? ""),
                        departure: String(detail.request.departure_date ?? ""),
                        purpose: String(detail.request.purpose ?? "tourism"),
                      })}
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ol className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:auto-cols-fr lg:grid-flow-col lg:grid-cols-none">
                  {detail.timeline.map((step, index) => (
                    <li key={`${step.ts}-${index}`} className="flex flex-col gap-1 border-t pt-2">
                      <StepIndex>
                        {padIndex(index)} · {formatColomboTime(step.ts)}
                      </StepIndex>
                      <span className="text-foreground">{step.note}</span>
                    </li>
                  ))}
                </ol>
              </CardContent>
            </Card>

            <div className="grid gap-4 xl:grid-cols-[1fr_340px]">
              <Card className="overflow-hidden pt-0">
                <CardHeader className="bg-primary/[0.05] pt-4.5 pb-3.5">
                  <CardTitle>{t("staff.workbench.aiBrief")}</CardTitle>
                  <CardDescription>
                    {t("staff.workbench.govModelConfidence", {
                      confidence: detail.brief.confidence ?? "medium",
                    })}
                  </CardDescription>
                  <CardAction>
                    <Badge variant="secondary">{t("staff.workbench.adviceOnly")}</Badge>
                  </CardAction>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <p className="text-sm leading-relaxed text-foreground">
                    {detail.brief.summary ?? t("staff.workbench.noAiBrief")}
                  </p>
                  {(detail.brief.flags?.length ?? 0) > 0 && (
                    <ItemGroup className="gap-2">
                      {detail.brief.flags?.map((flag) => (
                        <Item key={flag.rule_id} variant="outline" size="sm">
                          <ItemContent>
                            <ItemTitle className="text-destructive">{flag.rule_id}</ItemTitle>
                            <ItemDescription>
                              {flag.finding} · {flag.why_it_matters}
                            </ItemDescription>
                          </ItemContent>
                        </Item>
                      ))}
                    </ItemGroup>
                  )}
                  {(detail.brief.evidence_checked?.length ?? 0) > 0 && (
                    <Item variant="outline" size="sm">
                      <ItemContent>
                        <ItemTitle className="text-primary">
                          {t("staff.workbench.checked")}
                        </ItemTitle>
                        <ItemDescription>
                          {detail.brief.evidence_checked?.join(" · ")}
                        </ItemDescription>
                      </ItemContent>
                    </Item>
                  )}
                </CardContent>
                <CardFooter className="flex-col items-start gap-1 border-t">
                  <CardDescription>{t("staff.workbench.recommendation")}</CardDescription>
                  <span className="text-lg font-semibold text-primary capitalize">
                    {(detail.brief.recommendation ?? "review").replace("_", " ")}
                  </span>
                  {detail.brief.reasoning && <span>{detail.brief.reasoning}</span>}
                </CardFooter>
              </Card>

              <SectionCard
                title={
                  isGroupPermit
                    ? t("staff.workbench.groupRequestTitle")
                    : t("staff.workbench.travellerRecordsTitle")
                }
                description={t("staff.workbench.insideGovOnly")}
                className="self-start"
              >
                {isGroupPermit ? (
                  <KeyValueList
                    items={[
                      {
                        label: t("staff.park.colBlock"),
                        value: String(detail.request.block ?? "—"),
                      },
                      {
                        label: t("staff.railways.colDate"),
                        value: formatDate(String(detail.request.date ?? "")),
                      },
                      {
                        label: t("staff.workbench.jeeps"),
                        value: String(detail.request.jeeps ?? "—"),
                      },
                      {
                        label: t("staff.workbench.preferredStart"),
                        value: String(detail.request.preferred_start ?? "—"),
                      },
                      ...(detail.request.offered_start
                        ? [
                            {
                              label: t("staff.workbench.offeredStart"),
                              value: String(detail.request.offered_start),
                            },
                          ]
                        : []),
                    ]}
                  />
                ) : (
                  <div className="flex flex-col gap-4">
                    {detail.travellers.map((traveller) => (
                      <div
                        key={traveller.token}
                        className="border-b pb-3 last:border-b-0 last:pb-0"
                      >
                        <div className="mb-1 flex items-center justify-between gap-2">
                          <span className="font-semibold text-foreground">{traveller.label}</span>
                          <Badge variant={traveller.flags.length > 0 ? "destructive" : "secondary"}>
                            {traveller.decision
                              ? formatStatus(traveller.decision)
                              : traveller.flags.length > 0
                                ? t("staff.workbench.flagged")
                                : t("staff.workbench.pending")}
                          </Badge>
                        </div>
                        <KeyValueList
                          items={[
                            { label: t("staff.workbench.name"), value: traveller.record.name },
                            {
                              label: t("staff.workbench.nationality"),
                              value: traveller.record.nationality,
                            },
                            {
                              label: t("staff.workbench.passport"),
                              value: traveller.record.passport,
                              mono: true,
                            },
                            {
                              label: t("staff.workbench.passportValidUntil"),
                              value: traveller.record.passport_valid_until,
                            },
                            ...traveller.record.previous_records.map((visit) => ({
                              label: t("staff.workbench.visitDate", { date: visit.entry_date }),
                              value: `${visit.name} (${
                                visit.compliant
                                  ? t("staff.workbench.compliant")
                                  : t("staff.workbench.overstay")
                              })`,
                              tone: visit.compliant ? ("default" as const) : ("problem" as const),
                            })),
                          ]}
                        />
                        {canDecideTravellers && traveller.decision === null && (
                          <div className="mt-2 flex flex-wrap gap-2">
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={decideCase.isPending}
                              onClick={() => decideTraveller(traveller.token, "approve")}
                            >
                              {t("staff.workbench.approveName", { label: traveller.label })}
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={decideCase.isPending}
                              onClick={() => decideTraveller(traveller.token, "reject")}
                            >
                              {t("staff.workbench.rejectName", { label: traveller.label })}
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                    {canDecideTravellers && <Note>{t("staff.workbench.travellerNote")}</Note>}
                  </div>
                )}
                <Note className="pt-2">{t("staff.workbench.partnerOutcomeNote")}</Note>
              </SectionCard>
            </div>

            <Card>
              <CardHeader>
                <CardTitle>{t("staff.workbench.yourDecision")}</CardTitle>
                <CardDescription>{t("staff.workbench.decisionSignedDesc")}</CardDescription>
              </CardHeader>
              {isWaiting ? (
                <form onSubmit={submitDecision} className="contents">
                  <CardContent>
                    <FieldGroup>
                      {mutationError && (
                        <Alert variant="destructive">
                          <AlertDescription>{localizeApiError(mutationError)}</AlertDescription>
                        </Alert>
                      )}
                      <FieldSet>
                        <FieldLegend variant="label" className="sr-only">
                          {t("staff.workbench.decisionLegend")}
                        </FieldLegend>
                        <RadioGroup
                          value={decision}
                          onValueChange={(value) => setDecision(value as DecisionChoice)}
                          className="flex flex-wrap gap-4"
                        >
                          {decisionOptions.map((option) => (
                            <Field key={option.value} orientation="horizontal" className="w-auto">
                              <RadioGroupItem
                                value={option.value}
                                id={`decision-${option.value}`}
                              />
                              <FieldLabel
                                htmlFor={`decision-${option.value}`}
                                className="font-normal"
                              >
                                {option.label}
                              </FieldLabel>
                            </Field>
                          ))}
                        </RadioGroup>
                      </FieldSet>

                      {decision === "counter_offer" && (
                        <Field className="max-w-xs">
                          <FieldLabel htmlFor="start-time">
                            {t("staff.workbench.counterOfferLabel")}
                          </FieldLabel>
                          <Input
                            id="start-time"
                            name="start_time"
                            required
                            pattern="^\d{2}:\d{2}$"
                            value={startTime}
                            onChange={(event) => setStartTime(event.target.value)}
                            placeholder={detail.brief.suggested_start_time ?? "06:30"}
                          />
                        </Field>
                      )}

                      {decision === "request_info" ? (
                        <Field>
                          <FieldLabel htmlFor="question">
                            {t("staff.workbench.questionLabel")}
                          </FieldLabel>
                          <Textarea
                            id="question"
                            name="question"
                            rows={2}
                            required
                            minLength={5}
                            value={question}
                            onChange={(event) => setQuestion(event.target.value)}
                            placeholder={
                              detail.brief.suggested_question ??
                              t("staff.workbench.questionPlaceholder")
                            }
                          />
                        </Field>
                      ) : (
                        <Field data-invalid={noteMissing}>
                          <FieldLabel htmlFor="note">{t("staff.workbench.noteLabel")}</FieldLabel>
                          <Textarea
                            id="note"
                            name="note"
                            rows={2}
                            maxLength={1000}
                            required={noteRequired}
                            aria-invalid={noteMissing}
                            value={note}
                            onChange={(event) => setNote(event.target.value)}
                          />
                          <FieldDescription>{t("staff.workbench.noteHelper")}</FieldDescription>
                        </Field>
                      )}
                    </FieldGroup>
                  </CardContent>
                  <CardFooter>
                    <Button
                      type="submit"
                      size="lg"
                      disabled={decideCase.isPending || requestInfo.isPending || noteMissing}
                    >
                      {decideCase.isPending || requestInfo.isPending
                        ? t("staff.workbench.recording")
                        : t("staff.workbench.recordDecision")}
                    </Button>
                  </CardFooter>
                </form>
              ) : (
                <CardContent>
                  <Alert role="status">
                    <AlertTitle className="text-primary">
                      {t("staff.workbench.statePrefix", {
                        state: formatStatus(detail.summary.state),
                      })}
                    </AlertTitle>
                    <AlertDescription>
                      {detail.decision
                        ? t("staff.workbench.decisionPrefix", {
                            decision:
                              detail.decision === "mixed"
                                ? t("staff.workbench.mixedDecision")
                                : formatStatus(detail.decision),
                            note: detail.decision_note ? ` · ${detail.decision_note}` : "",
                            override: detail.override ? t("staff.workbench.overrideRecorded") : "",
                          })
                        : t("staff.workbench.waitingOrResolved")}
                    </AlertDescription>
                  </Alert>
                </CardContent>
              )}
            </Card>
          </div>
        ) : (
          <Card>
            <CardContent className="py-10">
              <Note>
                {selectedId && detailQuery.isPending
                  ? t("staff.workbench.loadingCase")
                  : visibleCases.length === 0 && !cases.isPending
                    ? t("staff.workbench.nothingToDecide")
                    : t("staff.workbench.selectCasePrompt")}
              </Note>
            </CardContent>
          </Card>
        )}
      </div>
    </StaffPortal>
  );
}
