import { useState, type FormEvent } from "react";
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
import type { ParsedChange, StateChangeRecord } from "@/lib/api";
import { formatColomboDateTime, padIndex } from "@/lib/format";
import { parkBlockRows } from "@/lib/park-status";
import {
  useCancelChange,
  useCommandHistory,
  useConfirmChange,
  useInterpret,
  useMe,
  useParkStatus,
} from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "English" },
];

export function CommandBoxPage() {
  const [language, setLanguage] = useState("en");
  const [text, setText] = useState(
    "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open.",
  );
  const [draft, setDraft] = useState<StateChangeRecord | null>(null);
  const [editableChanges, setEditableChanges] = useState<ParsedChange[]>([]);
  const [publishedRecord, setPublishedRecord] = useState<StateChangeRecord | null>(null);

  const me = useMe().data;
  const staff = me?.staff;
  const blocks = useParkStatus();
  const history = useCommandHistory();
  const interpret = useInterpret();
  const confirmChange = useConfirmChange();
  const cancelChange = useCancelChange();

  function handleInterpret(event: FormEvent) {
    event.preventDefault();
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    setPublishedRecord(null);
    interpret.mutate(
      { text: trimmed, language },
      {
        onSuccess: (record) => {
          setDraft(record);
          setEditableChanges(record.changes);
        },
      },
    );
  }

  function updateChange(index: number, patch: Partial<ParsedChange>) {
    setEditableChanges((current) =>
      current.map((item, idx) => (idx === index ? { ...item, ...patch } : item)),
    );
  }

  function handleConfirm() {
    if (!draft) return;
    confirmChange.mutate(
      { id: draft.id, changes: editableChanges },
      {
        onSuccess: (confirmed) => {
          setPublishedRecord(confirmed);
          setDraft(null);
        },
      },
    );
  }

  function handleCancel() {
    if (!draft) return;
    cancelChange.mutate(
      { id: draft.id },
      {
        onSuccess: () => {
          setDraft(null);
          setEditableChanges([]);
        },
      },
    );
  }

  const actionableCount = editableChanges.filter((item) => item.action !== "no_change").length;

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={
          staff
            ? `${staff.department} · ${staff.office}`
            : "Department of Wildlife Conservation · Yala National Park"
        }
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
            <form onSubmit={handleInterpret} className="contents">
              <CardContent className="flex flex-col gap-3">
                <ChoiceToggle
                  label="Language"
                  choices={languages}
                  value={language}
                  onChange={setLanguage}
                />
                <Field>
                  <FieldLabel htmlFor="command-text" className="sr-only">
                    What changed?
                  </FieldLabel>
                  <Textarea
                    id="command-text"
                    name="text"
                    rows={3}
                    required
                    minLength={3}
                    value={text}
                    onChange={(event) => {
                      setText(event.target.value);
                      if (draft) setDraft(null);
                    }}
                    className="text-sm"
                  />
                </Field>
                {interpret.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{interpret.error.message}</AlertDescription>
                  </Alert>
                )}
              </CardContent>
              <CardFooter className="gap-3">
                <Button type="submit" variant="outline" disabled={interpret.isPending}>
                  {interpret.isPending && (
                    <Loader2Icon className="animate-spin" aria-hidden="true" />
                  )}
                  {interpret.isPending ? "Interpreting…" : "Interpret"}
                </Button>
                {draft && (
                  <Note>
                    Interpreted via {draft.source === "model" ? "government model" : "rule parser"}
                  </Note>
                )}
              </CardFooter>
            </form>
          </Card>

          {draft && draft.changes.length === 0 && (
            <Alert variant="destructive">
              <AlertTitle>Could not understand</AlertTitle>
              <AlertDescription>
                {draft.message ?? "I could not understand this. Please rephrase."}
              </AlertDescription>
            </Alert>
          )}

          {draft && editableChanges.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>What I understood</CardTitle>
                <CardDescription>Check before publishing</CardDescription>
              </CardHeader>
              <CardContent className="grid gap-4 md:grid-cols-2">
                {editableChanges.map((change, index) => (
                  <Card key={`${change.target}-${index}`} size="sm" className="bg-muted/40">
                    <CardHeader>
                      <div className="flex items-center gap-2">
                        <StepIndex>{padIndex(index)}</StepIndex>
                        <Badge
                          variant={change.action === "close_block" ? "destructive" : "outline"}
                        >
                          {change.action.replace("_", " ")}
                        </Badge>
                      </div>
                      <CardDescription className="text-foreground">
                        {change.interpretation}
                      </CardDescription>
                    </CardHeader>
                    {change.action === "close_block" && (
                      <CardContent>
                        <FieldGroup className="gap-3">
                          <div className="grid grid-cols-2 gap-3">
                            <Field>
                              <FieldLabel htmlFor={`from-${index}`}>From</FieldLabel>
                              <Input
                                id={`from-${index}`}
                                type="date"
                                value={change.from_date ?? ""}
                                onChange={(event) =>
                                  updateChange(index, { from_date: event.target.value || null })
                                }
                              />
                            </Field>
                            <Field>
                              <FieldLabel htmlFor={`to-${index}`}>To</FieldLabel>
                              <Input
                                id={`to-${index}`}
                                type="date"
                                value={change.to_date ?? ""}
                                onChange={(event) =>
                                  updateChange(index, { to_date: event.target.value || null })
                                }
                              />
                            </Field>
                          </div>
                          <Field>
                            <FieldLabel htmlFor={`reason-${index}`}>
                              Reason shown to the public
                            </FieldLabel>
                            <Input
                              id={`reason-${index}`}
                              value={change.reason ?? ""}
                              onChange={(event) =>
                                updateChange(index, { reason: event.target.value || null })
                              }
                            />
                          </Field>
                        </FieldGroup>
                      </CardContent>
                    )}
                  </Card>
                ))}
              </CardContent>
              {draft.effects.length > 0 && (
                <CardContent>
                  <Alert>
                    <AlertTitle>Effect after publishing</AlertTitle>
                    <AlertDescription>
                      {draft.effects
                        .map(
                          (effect) =>
                            `${effect.target}: ${effect.total} existing permits (${effect.partner} partner, ${effect.citizen} citizen). New bookings for closed dates are refused.`,
                        )
                        .join(" ")}
                    </AlertDescription>
                  </Alert>
                </CardContent>
              )}
              <CardFooter className="flex-col items-start gap-3">
                {confirmChange.error && (
                  <Alert variant="destructive" className="w-full">
                    <AlertTitle>Not published</AlertTitle>
                    <AlertDescription>{confirmChange.error.message}</AlertDescription>
                  </Alert>
                )}
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    size="lg"
                    onClick={handleConfirm}
                    disabled={confirmChange.isPending || actionableCount === 0}
                  >
                    {confirmChange.isPending && (
                      <Loader2Icon className="animate-spin" aria-hidden="true" />
                    )}
                    Confirm and publish
                  </Button>
                  <Button
                    type="button"
                    size="lg"
                    variant="outline"
                    onClick={handleCancel}
                    disabled={cancelChange.isPending}
                  >
                    Cancel
                  </Button>
                </div>
              </CardFooter>
            </Card>
          )}

          {publishedRecord && (
            <Alert role="status">
              <AlertTitle className="text-primary">Published</AlertTitle>
              <AlertDescription>
                {publishedRecord.changes.map((item) => item.interpretation).join(" ")}
              </AlertDescription>
            </Alert>
          )}
        </div>

        <aside className="flex min-w-0 flex-col gap-4">
          <SectionCard
            title="Live park status · Yala"
            description="Read by every partner and the citizen assistant"
            action={<DataSourceBadge live={Boolean(blocks.data)} />}
          >
            {blocks.data ? (
              <KeyValueList items={parkBlockRows(blocks.data)} />
            ) : (
              <Note>{blocks.isPending ? "Loading park status…" : "Park status unavailable."}</Note>
            )}
          </SectionCard>

          <SectionCard
            title="Recent updates"
            action={<DataSourceBadge live={Boolean(history.data)} />}
          >
            {(history.data?.length ?? 0) > 0 ? (
              <ItemGroup className="gap-2">
                {history.data?.map((entry) => (
                  <Item key={entry.id} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>{entry.raw_text}</ItemTitle>
                      <ItemDescription>
                        {formatColomboDateTime(entry.published_at ?? entry.created_at)}
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                ))}
              </ItemGroup>
            ) : (
              <Note>{history.isPending ? "Loading history…" : "No updates published yet."}</Note>
            )}
          </SectionCard>
        </aside>
      </div>
    </StaffPortal>
  );
}
