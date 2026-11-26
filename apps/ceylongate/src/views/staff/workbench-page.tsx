import { useState } from "react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, StepIndex } from "@/components/typography";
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
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
import { padIndex } from "@/lib/format";
import { cn } from "@/lib/utils";
import { StaffPortal } from "@/views/staff/staff-portal";

type Decision = "approve" | "reject" | "request_info";

type EtaCase = {
  id: string;
  partner: string;
  travellers: string;
  flag: string;
  due: string;
  urgent?: boolean;
  traveller: string;
  summary: string;
  timeline: { time: string; event: string }[];
  brief: string;
  rule: { code: string; text: string };
  checked: string;
  recommendation: { decision: Decision; label: string; reason: string };
  record: { label: string; value: string }[];
  suggestedNote: string;
};

const cases: EtaCase[] = [
  {
    id: "case_0412",
    partner: "Cinnamon Life",
    travellers: "1 of 3 travellers",
    flag: "Name differs from record",
    due: "due in 2 h 10 min",
    traveller: "Traveller 3",
    summary:
      "Partner: Cinnamon Life Concierge · 3 travellers · arriving 3 Dec, leaving 10 Dec · tourism",
    timeline: [
      { time: "14:02", event: "Submitted by partner agent" },
      { time: "14:02", event: "Asked partner for accommodation" },
      { time: "14:02", event: "Partner agent answered" },
      { time: "14:03", event: "2 approved by policy, 1 flagged" },
    ],
    brief:
      'The traveller visited in March 2024 under the same passport number. The name on record is spelled "Mueller"; this application says "Müller". The earlier visit ended on time. This looks like a spelling difference, not a different person.',
    rule: {
      code: "R2_NAME_MISMATCH",
      text: "Name differs from a previous visit with the same passport number.",
    },
    checked:
      "Passport record · visit history (1 visit, compliant) · watchlist (clear) · accommodation (confirmed by partner)",
    recommendation: {
      decision: "approve",
      label: "Approve",
      reason: "Only rule R2 is triggered, and the evidence explains it. No other rule applies.",
    },
    record: [
      { label: "On application", value: "Lena Müller" },
      { label: "On 2024 record", value: "Lena Mueller" },
      { label: "Passport", value: "C01X••••71 · DEU" },
      { label: "Passport valid until", value: "Aug 2031" },
      { label: "First night", value: "Cinnamon Life, Colombo" },
    ],
    suggestedNote: "Spelling variant of the same name. Prior visit compliant.",
  },
  {
    id: "case_0409",
    partner: "Hill Country Tours (demo)",
    travellers: "1 of 2",
    flag: "Passport validity under 6 months",
    due: "due in 5 h",
    traveller: "Traveller 2",
    summary: "Partner: Hill Country Tours (demo) · 2 travellers · arriving 8 Dec · tourism",
    timeline: [
      { time: "13:47", event: "Submitted by partner agent" },
      { time: "13:47", event: "Checks run" },
      { time: "13:48", event: "1 approved by policy, 1 flagged" },
    ],
    brief:
      "The passport expires on 2 May 2027, five months after arrival. The stay is 9 days, so the passport is valid for the whole visit. There is no earlier visit on record.",
    rule: { code: "R1_PASSPORT_VALIDITY", text: "Passport valid under 6 months after arrival." },
    checked: "Passport record · visit history (none) · watchlist (clear)",
    recommendation: {
      decision: "approve",
      label: "Approve",
      reason: "The passport covers the whole stay. Rule R1 is precautionary here.",
    },
    record: [
      { label: "On application", value: "Tom Becker" },
      { label: "Passport", value: "GB55••••02 · GBR" },
      { label: "Passport valid until", value: "May 2027" },
      { label: "Stay", value: "8 Dec – 17 Dec" },
    ],
    suggestedNote: "Passport valid for the full stay.",
  },
  {
    id: "case_0401",
    partner: "Coastal Stays (demo)",
    travellers: "1 of 1",
    flag: "Stay over 30 days",
    due: "due in 40 min",
    urgent: true,
    traveller: "Traveller 1",
    summary:
      "Partner: Coastal Stays (demo) · 1 traveller · arriving 4 Dec, leaving 20 Jan · tourism",
    timeline: [
      { time: "11:15", event: "Submitted by partner agent" },
      { time: "11:15", event: "Checks run" },
      { time: "11:16", event: "Flagged by policy" },
    ],
    brief:
      "The planned stay is 47 days, over the 30-day limit for a tourist ETA. The traveller has two earlier compliant visits. A tourist ETA can be extended in country, but the request as made exceeds the rule.",
    rule: { code: "R6_STAY_LENGTH", text: "Stay over 30 days." },
    checked: "Passport record · visit history (2 visits, compliant) · watchlist (clear)",
    recommendation: {
      decision: "request_info",
      label: "Ask for more information",
      reason: "Ask whether the traveller will apply for an extension before day 30.",
    },
    record: [
      { label: "On application", value: "Marie Dubois" },
      { label: "Passport", value: "18FR••••44 · FRA" },
      { label: "Stay", value: "4 Dec – 20 Jan (47 days)" },
    ],
    suggestedNote: "",
  },
];

const decisions: { value: Decision; label: string }[] = [
  { value: "approve", label: "Approve" },
  { value: "reject", label: "Reject" },
  { value: "request_info", label: "Ask for more information" },
];

export function WorkbenchPage() {
  const [selectedId, setSelectedId] = useState(cases[0].id);
  const [decision, setDecision] = useState<Decision>(cases[0].recommendation.decision);
  const [note, setNote] = useState(cases[0].suggestedNote);
  const [decided, setDecided] = useState<string[]>([]);
  const current = cases.find((item) => item.id === selectedId) ?? cases[0];
  const isDecided = decided.includes(current.id);
  const waiting = cases.filter((item) => !decided.includes(item.id)).length;
  const steps = [...current.timeline, { time: "now", event: "Your decision" }];

  function selectCase(item: EtaCase) {
    setSelectedId(item.id);
    setNote(item.suggestedNote);
    setDecision(item.recommendation.decision);
  }

  return (
    <StaffPortal role="immigration">
      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <Card size="sm" className="self-start">
          <CardHeader>
            <CardTitle>Waiting for you</CardTitle>
            <CardAction>
              <Badge>{waiting}</Badge>
            </CardAction>
          </CardHeader>
          <CardContent>
            <ItemGroup className="gap-2" aria-label="Case queue">
              {cases.map((item) => {
                const done = decided.includes(item.id);
                return (
                  <Item
                    key={item.id}
                    variant={item.id === selectedId ? "outline" : "muted"}
                    size="sm"
                    render={
                      <button
                        type="button"
                        aria-current={item.id === selectedId}
                        onClick={() => selectCase(item)}
                      />
                    }
                    className={cn(
                      "text-left",
                      item.id === selectedId && "border-primary",
                      done && "opacity-60",
                    )}
                  >
                    <ItemContent>
                      <ItemTitle>{item.id} · ETA</ItemTitle>
                      <ItemDescription>
                        {item.partner} · {item.travellers}
                      </ItemDescription>
                      <ItemDescription className={cn(item.urgent && !done && "text-destructive")}>
                        {done ? "Decision recorded" : `${item.flag} · ${item.due}`}
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                );
              })}
            </ItemGroup>
          </CardContent>
          <CardFooter>
            <Note>
              Today 41 applications were approved automatically by policy. Only flagged ones come
              here.
            </Note>
          </CardFooter>
        </Card>

        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardDescription>
                Electronic Travel Authorisation · received through A2A
              </CardDescription>
              <CardTitle className="text-xl">{current.traveller} needs a decision</CardTitle>
              <CardDescription>{current.summary}</CardDescription>
              <CardAction>
                <a href={`#trace-${current.id}`}>Open trace ↗</a>
              </CardAction>
            </CardHeader>
            <CardContent>
              <ol className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:auto-cols-fr lg:grid-flow-col lg:grid-cols-none">
                {steps.map((step, index) => {
                  const last = index === steps.length - 1;
                  return (
                    <li key={step.event} className="flex flex-col gap-1 border-t pt-2">
                      <StepIndex className={cn(last && "text-muted-foreground")}>
                        {padIndex(index)} · {step.time}
                      </StepIndex>
                      <span className={cn("text-foreground", last && "font-semibold")}>
                        {step.event}
                      </span>
                    </li>
                  );
                })}
              </ol>
            </CardContent>
          </Card>

          <div className="grid gap-4 xl:grid-cols-[1fr_320px]">
            <Card>
              <CardHeader>
                <CardTitle>AI brief</CardTitle>
                <CardDescription>Government model · confidence high</CardDescription>
                <CardAction>
                  <Badge variant="secondary">Advice only</Badge>
                </CardAction>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <p className="text-sm leading-relaxed text-foreground">{current.brief}</p>
                <ItemGroup className="gap-2">
                  <Item variant="outline" size="sm">
                    <ItemContent>
                      <ItemTitle className="text-destructive">{current.rule.code}</ItemTitle>
                      <ItemDescription>{current.rule.text}</ItemDescription>
                    </ItemContent>
                  </Item>
                  <Item variant="outline" size="sm">
                    <ItemContent>
                      <ItemTitle className="text-primary">Checked</ItemTitle>
                      <ItemDescription>{current.checked}</ItemDescription>
                    </ItemContent>
                  </Item>
                </ItemGroup>
              </CardContent>
              <CardFooter className="flex-col items-start gap-1 border-t">
                <CardDescription>Recommendation</CardDescription>
                <span className="text-lg font-semibold text-primary">
                  {current.recommendation.label}
                </span>
                <span>{current.recommendation.reason}</span>
              </CardFooter>
            </Card>

            <SectionCard
              title={`${current.traveller} · record`}
              description="Inside government only"
              className="self-start"
            >
              <KeyValueList items={current.record} />
              <Note className="pt-2">The partner receives only the outcome and ETA number.</Note>
            </SectionCard>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Your decision</CardTitle>
              <CardDescription>
                Signed with your officer ID. The partner is notified at once.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <FieldGroup>
                <FieldSet>
                  <FieldLegend variant="label" className="sr-only">
                    Decision
                  </FieldLegend>
                  <RadioGroup
                    value={decision}
                    onValueChange={(value) => setDecision(value as Decision)}
                    disabled={isDecided}
                    className="flex flex-wrap gap-4"
                  >
                    {decisions.map((option) => (
                      <Field key={option.value} orientation="horizontal" className="w-auto">
                        <RadioGroupItem value={option.value} id={`decision-${option.value}`} />
                        <FieldLabel htmlFor={`decision-${option.value}`} className="font-normal">
                          {option.label}
                        </FieldLabel>
                      </Field>
                    ))}
                  </RadioGroup>
                </FieldSet>
                <Field>
                  <FieldLabel htmlFor="note">Note for the record</FieldLabel>
                  <Textarea
                    id="note"
                    rows={2}
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    disabled={isDecided}
                  />
                  <FieldDescription>
                    Required if you disagree with the recommendation.
                  </FieldDescription>
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter>
              {isDecided ? (
                <p role="status" className="font-semibold text-primary">
                  Decision recorded and signed. {current.partner} has been notified.
                </p>
              ) : (
                <Button size="lg" onClick={() => setDecided([...decided, current.id])}>
                  Record decision
                </Button>
              )}
            </CardFooter>
          </Card>
        </div>
      </div>
    </StaffPortal>
  );
}
