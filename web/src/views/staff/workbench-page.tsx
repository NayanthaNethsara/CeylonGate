import { useState } from "react";
import { Eyebrow, Note, Row, Tag } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { Textarea } from "@/components/ui/textarea";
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
  heading: string;
  summary: string;
  timeline: { time: string; event: string }[];
  brief: string;
  rule: { code: string; text: string };
  checked: string;
  recommendation: { decision: string; reason: string };
  record: { label: string; value: string; mono?: boolean }[];
  suggestedNote: string;
};

const cases: EtaCase[] = [
  {
    id: "case_0412",
    partner: "Cinnamon Life",
    travellers: "1 of 3 travellers",
    flag: "Name differs from record",
    due: "due in 2 h 10 min",
    heading: "Traveller 3 needs a decision",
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
      decision: "Approve",
      reason: "Only rule R2 is triggered, and the evidence explains it. No other rule applies.",
    },
    record: [
      { label: "On application", value: "Lena Müller" },
      { label: "On 2024 record", value: "Lena Mueller" },
      { label: "Passport", value: "C01X••••71 · DEU", mono: true },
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
    heading: "Traveller 2 needs a decision",
    summary: "Partner: Hill Country Tours (demo) · 2 travellers · arriving 8 Dec · tourism",
    timeline: [
      { time: "13:47", event: "Submitted by partner agent" },
      { time: "13:47", event: "Checks run" },
      { time: "13:48", event: "1 approved by policy, 1 flagged" },
    ],
    brief:
      "The passport expires on 2 May 2027, five months after arrival. The stay is 9 days, so the passport is valid for the whole visit. There is no earlier visit on record.",
    rule: {
      code: "R1_PASSPORT_VALIDITY",
      text: "Passport valid under 6 months after arrival.",
    },
    checked: "Passport record · visit history (none) · watchlist (clear)",
    recommendation: {
      decision: "Approve",
      reason: "The passport covers the whole stay. Rule R1 is precautionary here.",
    },
    record: [
      { label: "On application", value: "Tom Becker" },
      { label: "Passport", value: "GB55••••02 · GBR", mono: true },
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
    heading: "Traveller 1 needs a decision",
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
      decision: "Ask for more information",
      reason: "Ask whether the traveller will apply for an extension before day 30.",
    },
    record: [
      { label: "On application", value: "Marie Dubois" },
      { label: "Passport", value: "18FR••••44 · FRA", mono: true },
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

function CaseQueue({
  selectedId,
  decided,
  onSelect,
}: {
  selectedId: string;
  decided: string[];
  onSelect: (id: string) => void;
}) {
  const waiting = cases.filter((item) => !decided.includes(item.id));
  return (
    <nav
      aria-label="Case queue"
      className="flex shrink-0 flex-col border-b px-4 py-6 sm:px-8 lg:w-[340px] lg:border-r lg:border-b-0 lg:pr-6"
    >
      <div className="flex items-baseline justify-between border-b pb-3">
        <Eyebrow>Waiting for you</Eyebrow>
        <span className="font-heading text-[22px] font-bold text-foreground">{waiting.length}</span>
      </div>
      {cases.map((item) => {
        const selected = item.id === selectedId;
        const done = decided.includes(item.id);
        return (
          <button
            key={item.id}
            type="button"
            aria-current={selected}
            onClick={() => onSelect(item.id)}
            className={cn(
              "flex flex-col gap-1 border-b py-3.5 text-left hover:bg-muted/60",
              selected ? "border-l-2 border-l-primary pl-3" : "pl-3.5",
              done && "opacity-60",
            )}
          >
            <span
              className={cn("font-mono text-[13px]", selected ? "text-foreground" : "text-body")}
            >
              {item.id} · ETA
            </span>
            <span className={cn("text-sm", selected ? "text-foreground" : "text-body")}>
              {item.partner} · {item.travellers}
            </span>
            <span
              className={cn(
                "text-[13px]",
                item.urgent && !done ? "text-destructive" : "text-muted-foreground",
              )}
            >
              {done ? "Decision recorded" : `${item.flag} · ${item.due}`}
            </span>
          </button>
        );
      })}
      <Note className="pt-3">
        Today 41 applications were approved automatically by policy. Only flagged ones come here.
      </Note>
    </nav>
  );
}

export function WorkbenchPage() {
  const [selectedId, setSelectedId] = useState(cases[0].id);
  const [decision, setDecision] = useState<Decision>("approve");
  const [note, setNote] = useState(cases[0].suggestedNote);
  const [decided, setDecided] = useState<string[]>([]);
  const current = cases.find((item) => item.id === selectedId) ?? cases[0];
  const isDecided = decided.includes(current.id);
  const steps = [...current.timeline, { time: "now", event: "Your decision" }];

  function selectCase(id: string) {
    const next = cases.find((item) => item.id === id) ?? cases[0];
    setSelectedId(id);
    setNote(next.suggestedNote);
    setDecision(next.recommendation.decision === "Approve" ? "approve" : "request_info");
  }

  return (
    <StaffPortal
      role="immigration"
      sidebar={<CaseQueue selectedId={selectedId} decided={decided} onSelect={selectCase} />}
    >
      <div className="flex flex-wrap justify-between gap-3 border-b pb-5">
        <div className="flex flex-col gap-1.5">
          <Eyebrow>Electronic Travel Authorisation · received through A2A</Eyebrow>
          <h1 className="font-heading text-[26px] font-semibold tracking-tight sm:text-[30px]">
            {current.heading}
          </h1>
          <p className="text-base">{current.summary}</p>
        </div>
        <a href={`#trace-${current.id}`} className="self-start font-mono text-sm">
          Open trace ↗
        </a>
      </div>

      <ol className="grid grid-cols-2 gap-y-4 sm:grid-cols-3 lg:auto-cols-fr lg:grid-flow-col lg:grid-cols-none">
        {steps.map((step, index) => {
          const last = index === steps.length - 1;
          return (
            <li key={step.event} className="border-l px-4 first:border-l-0 first:pl-0">
              <span
                className={cn(
                  "mb-1.5 block font-mono text-xs",
                  last ? "text-muted-foreground" : "text-primary",
                )}
              >
                {String(index + 1).padStart(2, "0")} · {step.time}
              </span>
              <span className={cn("text-sm text-foreground", last && "font-semibold")}>
                {step.event}
              </span>
            </li>
          );
        })}
      </ol>

      <div className="flex flex-wrap gap-10">
        <section aria-label="AI brief" className="flex min-w-0 flex-[3_1_420px] flex-col gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <Tag>AI brief · advice only</Tag>
            <Note>Government model · confidence high</Note>
          </div>
          <p className="text-[17px] leading-relaxed text-foreground">{current.brief}</p>
          <div className="flex flex-col border-t">
            <div className="flex flex-wrap gap-x-4 gap-y-1 border-b py-3">
              <span className="min-w-[180px] font-mono text-[13px] text-destructive">
                {current.rule.code}
              </span>
              <span className="text-[15px]">{current.rule.text}</span>
            </div>
            <div className="flex flex-wrap gap-x-4 gap-y-1 border-b py-3">
              <span className="min-w-[180px] font-mono text-[13px] text-primary">Checked</span>
              <span className="flex-1 text-[15px]">{current.checked}</span>
            </div>
          </div>
          <div className="flex flex-col gap-1">
            <Eyebrow>Recommendation</Eyebrow>
            <span className="font-heading text-[22px] font-semibold text-primary">
              {current.recommendation.decision}
            </span>
            <span className="text-sm">{current.recommendation.reason}</span>
          </div>
        </section>

        <section aria-label="Traveller record" className="flex min-w-0 flex-[2_1_280px] flex-col">
          <Eyebrow className="border-b pb-2.5">
            {current.heading.split(" needs")[0]} · inside government only
          </Eyebrow>
          {current.record.map((field) => (
            <Row key={field.label}>
              <span>{field.label}</span>
              <span className={cn("text-foreground", field.mono && "font-mono")}>
                {field.value}
              </span>
            </Row>
          ))}
          <Note className="pt-2">The partner receives only the outcome and ETA number.</Note>
        </section>
      </div>

      <section aria-label="Decision" className="flex flex-col gap-3.5 border-t pt-5">
        <Eyebrow>Your decision</Eyebrow>
        <RadioGroup
          aria-label="Decision"
          value={decision}
          onValueChange={(value) => setDecision(value as Decision)}
          className="flex w-auto flex-wrap gap-0"
          disabled={isDecided}
        >
          {decisions.map((option) => {
            const checked = option.value === decision;
            return (
              <label
                key={option.value}
                className={cn(
                  "flex min-h-12 cursor-pointer items-center gap-2 border px-5 text-[15px] not-first:-ml-px",
                  checked
                    ? "relative z-10 border-foreground bg-foreground text-background"
                    : "border-border-strong text-foreground hover:bg-muted",
                )}
              >
                <RadioGroupItem value={option.value} className="data-checked:border-background" />
                {option.label}
              </label>
            );
          })}
        </RadioGroup>
        <label htmlFor="note" className="text-[13px] text-muted-foreground">
          Note for the record (required if you disagree with the recommendation)
        </label>
        <Textarea
          id="note"
          rows={2}
          value={note}
          onChange={(event) => setNote(event.target.value)}
          disabled={isDecided}
          className="max-w-[760px] text-[15px]"
        />
        <div className="flex flex-wrap items-center gap-4">
          {isDecided ? (
            <p role="status" className="text-[15px] font-semibold text-primary">
              Decision recorded and signed. {current.partner} has been notified.
            </p>
          ) : (
            <>
              <Button onClick={() => setDecided([...decided, current.id])}>Record decision</Button>
              <Note className="text-[13px]">
                Signed with your officer ID. The partner is notified at once.
              </Note>
            </>
          )}
        </div>
      </section>
    </StaffPortal>
  );
}
