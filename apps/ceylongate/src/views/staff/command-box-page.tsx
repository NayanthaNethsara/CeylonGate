import { useState } from "react";
import { Loader2Icon } from "lucide-react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { DataSourceBadge } from "@/components/data-source-badge";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader, StepIndex } from "@/components/typography";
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
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { Textarea } from "@/components/ui/textarea";
import { parkBlockRows } from "@/lib/park-status";
import { useAccessToken, usePublishOfficerUpdate, useYalaBlocks } from "@/lib/queries";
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
  const token = useAccessToken();
  const blocks = useYalaBlocks();
  const publishUpdate = usePublishOfficerUpdate();

  function recordPublished(summary: string) {
    setStage("published");
    setHistory([{ text: summary, by: "You · just now" }, ...history]);
  }

  function publish() {
    if (!token) {
      recordPublished("Block 1 closed 4–6 Dec · flooding");
      return;
    }
    publishUpdate.mutate(text, { onSuccess: () => recordPublished(text) });
  }

  return (
    <StaffPortal role="warden">
      <PageHeader
        eyebrow="Department of Wildlife Conservation · Yala National Park"
        title="Publish a field update"
        description="Write what changed in your own words. Nothing goes live until you confirm."
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>What changed?</CardTitle>
              <CardDescription>Sinhala, Tamil or English</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <ChoiceToggle
                label="Language"
                choices={languages}
                value={language}
                onChange={setLanguage}
              />
              <Textarea
                aria-label="What changed?"
                rows={3}
                value={text}
                onChange={(event) => {
                  setText(event.target.value);
                  setStage("draft");
                }}
                className="text-sm"
              />
            </CardContent>
            <CardFooter className="gap-3">
              <Button variant="outline" onClick={() => setStage("interpreted")}>
                Interpret
              </Button>
              {stage !== "draft" && <Note>Interpreted by the government model · 1.2 s</Note>}
            </CardFooter>
          </Card>

          {stage !== "draft" && (
            <Card>
              <CardHeader>
                <CardTitle>What I understood</CardTitle>
                <CardDescription>Check before publishing</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-2">
                <Card size="sm" className="bg-muted/40">
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <StepIndex>01</StepIndex>
                      <Badge variant="destructive">Close block</Badge>
                    </div>
                    <CardDescription className="text-foreground">
                      Block 1 will be closed from Thu 4 Dec to Sat 6 Dec because of flooding.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <FieldGroup className="gap-3">
                      <div className="grid grid-cols-2 gap-3">
                        <Field>
                          <FieldLabel htmlFor="from">From</FieldLabel>
                          <Input id="from" type="date" defaultValue="2026-12-04" />
                        </Field>
                        <Field>
                          <FieldLabel htmlFor="to">To</FieldLabel>
                          <Input id="to" type="date" defaultValue="2026-12-06" />
                        </Field>
                      </div>
                      <Field>
                        <FieldLabel htmlFor="reason">Reason shown to the public</FieldLabel>
                        <Input id="reason" defaultValue="Flooding" />
                      </Field>
                    </FieldGroup>
                  </CardContent>
                </Card>
                <Card size="sm" className="bg-muted/40">
                  <CardHeader>
                    <div className="flex items-center gap-2">
                      <StepIndex>02</StepIndex>
                      <Badge variant="outline">No change</Badge>
                    </div>
                    <CardDescription className="text-foreground">
                      Block 5 stays open. It is already open, so nothing will be published for it.
                    </CardDescription>
                  </CardHeader>
                </Card>
              </CardContent>
              <CardContent>
                <Alert>
                  <AlertTitle>Effect after publishing</AlertTitle>
                  <AlertDescription>
                    38 existing permits fall in this window (31 through partners, 7 citizens). Every
                    holder is told, and partners and the citizen assistant offer Block 5
                    automatically. New bookings for Block 1 on these dates are refused.
                  </AlertDescription>
                </Alert>
              </CardContent>
              <CardFooter className="gap-2">
                {stage === "interpreted" ? (
                  <div className="flex flex-col gap-3">
                    {publishUpdate.error && (
                      <Alert variant="destructive">
                        <AlertTitle>Not published</AlertTitle>
                        <AlertDescription>{publishUpdate.error.message}</AlertDescription>
                      </Alert>
                    )}
                    <div className="flex flex-wrap items-center gap-2">
                      <Button size="lg" onClick={publish} disabled={publishUpdate.isPending}>
                        {publishUpdate.isPending && (
                          <Loader2Icon className="animate-spin" aria-hidden="true" />
                        )}
                        Confirm and publish
                      </Button>
                      <Button size="lg" variant="outline" onClick={() => setStage("draft")}>
                        Cancel
                      </Button>
                      {!token && <Note>Demo mode: sign in to publish to the live gateway.</Note>}
                    </div>
                  </div>
                ) : (
                  <Alert role="status">
                    <AlertTitle className="text-primary">Published</AlertTitle>
                    <AlertDescription>
                      {publishUpdate.data?.reply ??
                        "Block 1 is closed for every partner and the citizen assistant."}
                    </AlertDescription>
                  </Alert>
                )}
              </CardFooter>
            </Card>
          )}
        </div>

        <aside className="flex min-w-0 flex-col gap-4">
          <SectionCard
            title="Live park status · Yala"
            description="Read by every partner and the citizen assistant"
            action={<DataSourceBadge live={Boolean(blocks.data)} />}
          >
            <KeyValueList
              items={
                blocks.data
                  ? parkBlockRows(blocks.data)
                  : [1, 2, 3, 4, 5].map((block) => {
                      const closed = block === 1 && blockOneClosed;
                      return {
                        label: `Block ${block}`,
                        value: closed ? "Closed 4–6 Dec" : "Open",
                        tone: closed ? ("problem" as const) : ("primary" as const),
                      };
                    })
              }
            />
          </SectionCard>

          <SectionCard title="Recent updates">
            <ItemGroup className="gap-2">
              {history.map((entry) => (
                <Item key={entry.by} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{entry.text}</ItemTitle>
                    <ItemDescription>{entry.by}</ItemDescription>
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>
            <a href="#history" className="mt-3 inline-block">
              See all updates and audit records
            </a>
          </SectionCard>
        </aside>
      </div>
    </StaffPortal>
  );
}
