import { useState } from "react";
import { UnderlineField } from "@/components/field";
import { Segmented } from "@/components/segmented";
import {
  Eyebrow,
  Note,
  PageIntro,
  Row,
  SectionHeading,
  StepIndex,
  Tag,
} from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { StaffPortal } from "@/views/staff/staff-portal";

type Stage = "draft" | "interpreted" | "published";

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "English" },
];

const initialHistory = [
  { text: "Block 3 reopened after road repair", by: "K. Perera · 21 Nov, 07:10" },
  { text: "Block 3 closed for road repair", by: "S. Fernando · 14 Nov, 16:42" },
];

export function CommandBoxPage() {
  const [language, setLanguage] = useState("en");
  const [stage, setStage] = useState<Stage>("interpreted");
  const [text, setText] = useState(
    "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open.",
  );
  const [history, setHistory] = useState(initialHistory);
  const blockOneClosed = stage === "published";

  function publish() {
    setStage("published");
    setHistory([
      { text: "Block 1 closed 4–6 Dec · flooding", by: "K. Perera · just now" },
      ...history,
    ]);
  }

  return (
    <StaffPortal role="warden">
      <div className="flex flex-wrap gap-12">
        <section className="flex min-w-0 flex-[3_1_520px] flex-col gap-7">
          <PageIntro
            eyebrow="Department of Wildlife Conservation · Yala National Park"
            title="Publish a field update"
            description="Write what changed in your own words. Nothing goes live until you confirm."
          />

          <div className="flex flex-col gap-2.5">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <label
                htmlFor="cmd"
                className="text-[11px] font-semibold tracking-[0.08em] text-muted-foreground uppercase"
              >
                What changed?
              </label>
              <Segmented
                label="Language"
                size="sm"
                options={languages}
                value={language}
                onChange={setLanguage}
              />
            </div>
            <Textarea
              id="cmd"
              rows={3}
              value={text}
              onChange={(event) => {
                setText(event.target.value);
                setStage("draft");
              }}
              className="text-[17px]"
            />
            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="ink" size="sm" onClick={() => setStage("interpreted")}>
                Interpret
              </Button>
              {stage !== "draft" && (
                <Note className="text-[13px]">Interpreted by the government model · 1.2 s</Note>
              )}
            </div>
          </div>

          {stage !== "draft" && (
            <>
              <div className="flex flex-col gap-3.5">
                <Eyebrow>What I understood · check before publishing</Eyebrow>
                <div className="grid border-t md:grid-cols-2">
                  <div className="flex flex-col gap-3 border-b py-4.5 md:border-b-0 md:pr-6">
                    <div className="flex items-center gap-2.5">
                      <StepIndex>01</StepIndex>
                      <Tag tone="problem">Close block</Tag>
                    </div>
                    <p className="text-base leading-normal text-foreground">
                      Block 1 will be closed from Thu 4 Dec to Sat 6 Dec because of flooding.
                    </p>
                    <div className="grid grid-cols-2 gap-3">
                      <UnderlineField
                        id="from"
                        label="From"
                        type="date"
                        defaultValue="2026-12-04"
                      />
                      <UnderlineField id="to" label="To" type="date" defaultValue="2026-12-06" />
                    </div>
                    <UnderlineField
                      id="reason"
                      label="Reason shown to the public"
                      defaultValue="Flooding"
                    />
                  </div>
                  <div className="flex flex-col gap-3 py-4.5 md:border-l md:pl-6">
                    <div className="flex items-center gap-2.5">
                      <StepIndex>02</StepIndex>
                      <Tag tone="neutral">No change</Tag>
                    </div>
                    <p className="text-base leading-normal text-foreground">
                      Block 5 stays open. It is already open, so nothing will be published for it.
                    </p>
                  </div>
                </div>
              </div>

              <div className="flex flex-col gap-1.5 border-y py-4">
                <Eyebrow>Effect after publishing</Eyebrow>
                <p className="text-[15px] leading-relaxed">
                  38 existing permits fall in this window (31 through partners, 7 citizens). Every
                  holder is told, and partners and the citizen assistant offer Block 5
                  automatically. New bookings for Block 1 on these dates are refused.
                </p>
              </div>

              {stage === "interpreted" ? (
                <div className="flex flex-wrap gap-2.5">
                  <Button onClick={publish}>Confirm and publish</Button>
                  <Button variant="outline" onClick={() => setStage("draft")}>
                    Cancel
                  </Button>
                </div>
              ) : (
                <p role="status" className="text-[15px] font-semibold text-primary">
                  Published. Block 1 is closed for every partner and the citizen assistant.
                </p>
              )}
            </>
          )}
        </section>

        <aside className="flex min-w-0 flex-[2_1_300px] flex-col gap-8">
          <div className="flex flex-col">
            <SectionHeading>Live park status · Yala</SectionHeading>
            {[1, 2, 3, 4, 5].map((block) => {
              const closed = block === 1 && blockOneClosed;
              return (
                <Row key={block}>
                  <span className="text-foreground">Block {block}</span>
                  <span
                    className={
                      closed ? "font-semibold text-destructive" : "font-semibold text-primary"
                    }
                  >
                    {closed ? "Closed 4–6 Dec" : "Open"}
                  </span>
                </Row>
              );
            })}
            <Note className="pt-2">
              The same status is read by every partner and the citizen assistant.
            </Note>
          </div>

          <div id="history" className="flex flex-col">
            <SectionHeading>Recent updates</SectionHeading>
            {history.map((entry) => (
              <div key={entry.by} className="flex flex-col gap-0.5 border-b py-3">
                <span className="text-foreground">{entry.text}</span>
                <span className="text-[13px] text-muted-foreground">{entry.by}</span>
              </div>
            ))}
            <a href="#history" className="pt-2.5 text-sm">
              See all updates and audit records
            </a>
          </div>
        </aside>
      </div>
    </StaffPortal>
  );
}
