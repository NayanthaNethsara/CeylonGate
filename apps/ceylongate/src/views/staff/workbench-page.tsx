import { useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, StepIndex } from "@/components/typography";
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
import { formatColomboDate, formatColomboTime, formatRelativeDue, padIndex } from "@/lib/format";
import { useCase, useCases, useDecideCase, useRequestInfo, useWorkbenchStats } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { StaffPortal } from "@/views/staff/staff-portal";

type DecisionChoice = "approve" | "reject" | "request_info" | "counter_offer";

const queueFilters = [
  { value: "awaiting_officer", label: "Waiting" },
  { value: "breached", label: "Breached" },
  { value: "all", label: "All" },
];

export function WorkbenchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [filter, setFilter] = useState("awaiting_officer");
  const cases = useCases(filter === "all" ? null : "awaiting_officer");
  const stats = useWorkbenchStats();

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
  const decisionOptions: { value: DecisionChoice; label: string }[] = isGroupPermit
    ? [
        { value: "approve", label: "Approve requested start time" },
        { value: "counter_offer", label: "Counter-offer start time" },
        { value: "reject", label: "Reject" },
      ]
    : [
        { value: "approve", label: "Approve" },
        { value: "reject", label: "Reject" },
        { value: "request_info", label: "Ask for more information" },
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
      {(slaBreached > 0 || slaDueSoon > 0) && (
        <Alert variant="destructive">
          <AlertTitle>SLA attention required</AlertTitle>
          <AlertDescription>
            {slaBreached > 0
              ? `${slaBreached} case(s) have breached the 4-hour SLA.`
              : `${slaDueSoon} case(s) are due within 1 hour.`}
            {slaBreached > 0 && slaDueSoon > 0
              ? ` ${slaDueSoon} additional case(s) are due within 1 hour.`
              : ""}
          </AlertDescription>
        </Alert>
      )}
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card size="sm" className="self-start">
          <CardHeader>
            <CardTitle>Case queue</CardTitle>
            <CardAction>
              <Badge>{visibleCases.length}</Badge>
            </CardAction>
            <CardDescription>
              <ChoiceToggle
                label="Queue filter"
                choices={queueFilters}
                value={filter}
                onChange={setFilter}
              />
            </CardDescription>
          </CardHeader>
          <CardContent>
            {visibleCases.length > 0 ? (
              <ItemGroup className="gap-2" aria-label="Case queue">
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
                            {item.id} · {item.skill === "group_permit_request" ? "Group" : "ETA"}
                          </span>
                          {item.sla_status === "breached" && (
                            <Badge variant="destructive">SLA breached</Badge>
                          )}
                          {item.sla_status === "due_soon" && (
                            <Badge variant="outline">SLA due soon</Badge>
                          )}
                        </ItemTitle>
                        <ItemDescription>
                          {item.partner_name} ·{" "}
                          {item.skill === "group_permit_request"
                            ? item.state
                            : `${item.flagged} of ${item.travellers} flagged`}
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
                {cases.isPending
                  ? "Loading cases…"
                  : "No cases in this queue. Policy handles routine requests automatically."}
              </Note>
            )}
          </CardContent>
          <CardFooter>
            <Note>
              Today {stats.data?.auto_approved_today ?? 0} travellers were approved automatically by
              policy.
            </Note>
          </CardFooter>
        </Card>

        {detail ? (
          <div className="flex min-w-0 flex-col gap-4">
            <Card>
              <CardHeader>
                <CardDescription>
                  {isGroupPermit
                    ? "Group safari permit · received through A2A"
                    : "Electronic Travel Authorisation · received through A2A"}
                </CardDescription>
                <CardTitle className="flex flex-wrap items-center gap-2 text-xl">
                  <span>
                    <span className="font-mono">{detail.summary.id}</span> ·{" "}
                    {detail.summary.partner_name}
                  </span>
                  {detail.summary.sla_status === "breached" && (
                    <Badge variant="destructive">SLA breached</Badge>
                  )}
                  {detail.summary.sla_status === "due_soon" && (
                    <Badge variant="outline">SLA due soon</Badge>
                  )}
                </CardTitle>
                <CardDescription>
                  {isGroupPermit
                    ? `Block ${String(detail.request.block ?? "")} · ${String(detail.request.date ?? "")} · ${String(detail.request.jeeps ?? "")} jeeps`
                    : `${detail.summary.travellers} travellers · arriving ${String(detail.request.arrival_date ?? "")}, leaving ${String(detail.request.departure_date ?? "")} · ${String(detail.request.purpose ?? "tourism")}`}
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
                  <CardTitle>AI brief</CardTitle>
                  <CardDescription>
                    Government model · confidence {detail.brief.confidence ?? "medium"}
                  </CardDescription>
                  <CardAction>
                    <Badge variant="secondary">Advice only</Badge>
                  </CardAction>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  <p className="text-sm leading-relaxed text-foreground">
                    {detail.brief.summary ??
                      "No AI brief yet. The model was unavailable; the brief is added when it is back."}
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
                        <ItemTitle className="text-primary">Checked</ItemTitle>
                        <ItemDescription>
                          {detail.brief.evidence_checked?.join(" · ")}
                        </ItemDescription>
                      </ItemContent>
                    </Item>
                  )}
                </CardContent>
                <CardFooter className="flex-col items-start gap-1 border-t">
                  <CardDescription>Recommendation</CardDescription>
                  <span className="text-lg font-semibold text-primary capitalize">
                    {(detail.brief.recommendation ?? "review").replace("_", " ")}
                  </span>
                  {detail.brief.reasoning && <span>{detail.brief.reasoning}</span>}
                </CardFooter>
              </Card>

              <SectionCard
                title={isGroupPermit ? "Group permit request" : "Traveller records"}
                description="Inside government only"
                className="self-start"
              >
                {isGroupPermit ? (
                  <KeyValueList
                    items={[
                      { label: "Block", value: String(detail.request.block ?? "—") },
                      {
                        label: "Date",
                        value: formatColomboDate(String(detail.request.date ?? "")),
                      },
                      { label: "Jeeps", value: String(detail.request.jeeps ?? "—") },
                      {
                        label: "Preferred start",
                        value: String(detail.request.preferred_start ?? "—"),
                      },
                      ...(detail.request.offered_start
                        ? [
                            {
                              label: "Offered start",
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
                            {traveller.decision ??
                              (traveller.flags.length > 0 ? "Flagged" : "Pending")}
                          </Badge>
                        </div>
                        <KeyValueList
                          items={[
                            { label: "Name", value: traveller.record.name },
                            { label: "Nationality", value: traveller.record.nationality },
                            { label: "Passport", value: traveller.record.passport, mono: true },
                            {
                              label: "Passport valid until",
                              value: traveller.record.passport_valid_until,
                            },
                            ...traveller.record.previous_records.map((visit) => ({
                              label: `Visit ${visit.entry_date}`,
                              value: `${visit.name} (${visit.compliant ? "compliant" : "overstay"})`,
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
                              Approve {traveller.label}
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              disabled={decideCase.isPending}
                              onClick={() => decideTraveller(traveller.token, "reject")}
                            >
                              Reject {traveller.label}
                            </Button>
                          </div>
                        )}
                      </div>
                    ))}
                    {canDecideTravellers && (
                      <Note>
                        Deciding one traveller uses the note under Your decision. The whole-case
                        decision applies to everyone still undecided.
                      </Note>
                    )}
                  </div>
                )}
                <Note className="pt-2">
                  The partner receives only the outcome and reference number.
                </Note>
              </SectionCard>
            </div>

            <Card>
              <CardHeader>
                <CardTitle>Your decision</CardTitle>
                <CardDescription>
                  Signed with your officer ID. The partner is notified at once.
                </CardDescription>
              </CardHeader>
              {isWaiting ? (
                <form onSubmit={submitDecision} className="contents">
                  <CardContent>
                    <FieldGroup>
                      {mutationError && (
                        <Alert variant="destructive">
                          <AlertDescription>{mutationError.message}</AlertDescription>
                        </Alert>
                      )}
                      <FieldSet>
                        <FieldLegend variant="label" className="sr-only">
                          Decision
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
                          <FieldLabel htmlFor="start-time">Counter-offer start time</FieldLabel>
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
                          <FieldLabel htmlFor="question">Question for the partner agent</FieldLabel>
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
                              "Ask whether the traveller will apply for an extension before day 30."
                            }
                          />
                        </Field>
                      ) : (
                        <Field>
                          <FieldLabel htmlFor="note">Note for the record</FieldLabel>
                          <Textarea
                            id="note"
                            name="note"
                            rows={2}
                            value={note}
                            onChange={(event) => setNote(event.target.value)}
                          />
                          <FieldDescription>
                            Required if your decision differs from the AI recommendation.
                          </FieldDescription>
                        </Field>
                      )}
                    </FieldGroup>
                  </CardContent>
                  <CardFooter>
                    <Button
                      type="submit"
                      size="lg"
                      disabled={decideCase.isPending || requestInfo.isPending}
                    >
                      {decideCase.isPending || requestInfo.isPending
                        ? "Recording…"
                        : "Record decision"}
                    </Button>
                  </CardFooter>
                </form>
              ) : (
                <CardContent>
                  <Alert role="status">
                    <AlertTitle className="text-primary">
                      State: {detail.summary.state.replace("_", " ")}
                    </AlertTitle>
                    <AlertDescription>
                      {detail.decision
                        ? `Decision: ${detail.decision === "mixed" ? "mixed, decided per traveller" : detail.decision}${detail.decision_note ? ` · ${detail.decision_note}` : ""}${detail.override ? " · Override recorded" : ""}`
                        : "Waiting on partner or already resolved."}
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
                {detailQuery.isPending
                  ? "Loading case details…"
                  : "Select a case from the queue to inspect its brief and record."}
              </Note>
            </CardContent>
          </Card>
        )}
      </div>
    </StaffPortal>
  );
}
