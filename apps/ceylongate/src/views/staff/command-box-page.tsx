import { useState, type FormEvent } from "react";
import { Loader2Icon } from "lucide-react";
import { Link } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { formatColomboDate, formatColomboDateTime, padIndex } from "@/lib/format";
import { parkBlockRows, trainStatusRows } from "@/lib/park-status";
import {
  useCancelChange,
  useCommandHistory,
  useConfirmChange,
  useInterpret,
  useMe,
  useParkStatus,
  useTrainStatus,
} from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "English" },
];

const EXAMPLES: Record<string, string> = {
  wildlife: "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open.",
  railways: "Delay train 1015 by 30 minutes due to signal fault.",
};

const PRESETS: Record<string, { label: string; command: string }[]> = {
  wildlife: [
    {
      label: "Close Block 1 (flooding)",
      command: "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open.",
    },
    {
      label: "Close Block 2 (rain)",
      command: "Close Yala Block 2 for 2 days due to heavy rain.",
    },
    {
      label: "Reopen Block 1",
      command: "Reopen Yala Block 1.",
    },
  ],
  railways: [
    {
      label: "Delay 1015 (30m)",
      command: "Delay train 1015 by 30 minutes due to signal fault.",
    },
    {
      label: "Cancel 1005 (landslide)",
      command: "Cancel train 1005 for 2 days due to landslide risk.",
    },
    {
      label: "Restore 1005",
      command: "Restore train 1005.",
    },
  ],
};

const ACTION_LABELS: Record<ParsedChange["action"], string> = {
  close_block: "closed",
  open_block: "opened again",
  cancel_run: "cancelled",
  restore_run: "running again",
  delay_run: "delayed",
  add_carriage: "add carriage",
  update_fare: "update fare",
  generate_runs: "generate runs",
  no_change: "no change",
};

const DATED_ACTIONS = new Set<ParsedChange["action"]>([
  "close_block",
  "cancel_run",
  "restore_run",
  "delay_run",
  "add_carriage",
  "generate_runs",
]);
const STOPPING_ACTIONS = new Set<ParsedChange["action"]>([
  "close_block",
  "cancel_run",
  "delay_run",
]);

function targetLabel(service: ParsedChange["service"], target: string): string {
  return service === "railways" ? `Train ${target}` : `Block ${target.replace("yala-b", "")}`;
}

function changeLabel(change: ParsedChange): string {
  const label = `${targetLabel(change.service, change.target)} ${ACTION_LABELS[change.action]}`;
  if (!DATED_ACTIONS.has(change.action) || !change.from_date) return label;
  const from = formatColomboDate(change.from_date);
  const to = formatColomboDate(change.to_date ?? change.from_date);
  return from === to ? `${label} ${from}` : `${label} ${from} to ${to}`;
}

export function CommandBoxPage() {
  const [language, setLanguage] = useState("en");
  const [textDraft, setTextDraft] = useState<string | null>(null);
  const [draft, setDraft] = useState<StateChangeRecord | null>(null);
  const [editableChanges, setEditableChanges] = useState<ParsedChange[]>([]);
  const [publishedRecord, setPublishedRecord] = useState<StateChangeRecord | null>(null);

  const me = useMe().data;
  const staff = me?.staff;
  const isWildlife = staff?.department_id === "wildlife";
  const isRailways = staff?.department_id === "railways";
  const service = isWildlife ? "wildlife" : "railways";
  const text = textDraft ?? (staff ? EXAMPLES[service] : "");
  const blocks = useParkStatus(isWildlife);
  const trains = useTrainStatus(isRailways);
  const history = useCommandHistory();
  const interpret = useInterpret();
  const confirmChange = useConfirmChange();
  const cancelChange = useCancelChange();

  function runCommand(commandText: string, cmdLang = language) {
    setPublishedRecord(null);
    setTextDraft(commandText);
    interpret.mutate(
      { text: commandText, language: cmdLang },
      {
        onSuccess: (record) => {
          setDraft(record);
          setEditableChanges(record.changes);
        },
      },
    );
  }

  function handleInterpret(event: FormEvent) {
    event.preventDefault();
    const trimmed = text.trim();
    if (trimmed.length < 3) return;
    runCommand(trimmed);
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
        eyebrow={staff ? `${staff.department} · ${staff.office}` : "Loading workspace…"}
        title="AI Command Box"
        description="Write what changed in Sinhala, Tamil, or English. Nothing goes live until you review and confirm."
        action={
          isWildlife ? (
            <Link to="/staff/park" className={buttonVariants({ variant: "outline" })}>
              Park &amp; blocks dashboard
            </Link>
          ) : isRailways ? (
            <Link to="/staff/capacity" className={buttonVariants({ variant: "outline" })}>
              Trains &amp; capacity
            </Link>
          ) : undefined
        }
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
                {staff && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-muted-foreground">Presets:</span>
                    {(PRESETS[service] ?? []).map((preset) => (
                      <Button
                        key={preset.label}
                        type="button"
                        variant="outline"
                        size="xs"
                        onClick={() => {
                          setTextDraft(preset.command);
                          if (draft) setDraft(null);
                        }}
                      >
                        {preset.label}
                      </Button>
                    ))}
                  </div>
                )}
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
                      setTextDraft(event.target.value);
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
                          variant={STOPPING_ACTIONS.has(change.action) ? "destructive" : "outline"}
                        >
                          {ACTION_LABELS[change.action]}
                        </Badge>
                      </div>
                      <CardTitle>{changeLabel(change)}</CardTitle>
                      <CardDescription className="text-foreground">
                        {change.interpretation}
                      </CardDescription>
                    </CardHeader>
                    {DATED_ACTIONS.has(change.action) && (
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
                          {STOPPING_ACTIONS.has(change.action) && (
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
                          )}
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
                            `${targetLabel(service, effect.target)}: ${effect.total} existing ${isWildlife ? "permits" : "bookings"} (${effect.partner} partner, ${effect.citizen} citizen). New bookings for these dates are refused.`,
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
          {isWildlife && (
            <SectionCard
              title="Live park status · Yala"
              description="Read by every partner and the citizen assistant"
            >
              {blocks.data ? (
                <KeyValueList items={parkBlockRows(blocks.data)} />
              ) : (
                <Note>
                  {blocks.isPending ? "Loading park status…" : "Park status unavailable."}
                </Note>
              )}
            </SectionCard>
          )}
          {isRailways && (
            <SectionCard
              title="Live train status"
              description="Read by every partner and the citizen assistant"
            >
              {trains.data ? (
                <KeyValueList items={trainStatusRows(trains.data)} />
              ) : (
                <Note>
                  {trains.isPending ? "Loading train status…" : "Train status unavailable."}
                </Note>
              )}
            </SectionCard>
          )}

          <SectionCard title="Recent updates">
            {(history.data?.length ?? 0) > 0 ? (
              <ItemGroup className="gap-2">
                {history.data?.map((entry) => (
                  <Item key={entry.id} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>{entry.raw_text}</ItemTitle>
                      <ItemDescription className="flex items-center gap-2">
                        <span>{formatColomboDateTime(entry.published_at ?? entry.created_at)}</span>
                        <Badge variant="outline">
                          {entry.source === "manual" ? "Manual" : "AI"}
                        </Badge>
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
