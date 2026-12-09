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
import { padIndex } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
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

const PRESETS: Record<string, { labelKey: TranslationKey; command: string }[]> = {
  wildlife: [
    {
      labelKey: "staff.command.preset.closeB1",
      command: "Close Yala Block 1 for 3 days due to flooding; keep Block 5 open.",
    },
    {
      labelKey: "staff.command.preset.closeB2",
      command: "Close Yala Block 2 for 2 days due to heavy rain.",
    },
    {
      labelKey: "staff.command.preset.reopenB1",
      command: "Reopen Yala Block 1.",
    },
  ],
  railways: [
    {
      labelKey: "staff.command.preset.delay1015",
      command: "Delay train 1015 by 30 minutes due to signal fault.",
    },
    {
      labelKey: "staff.command.preset.cancel1005",
      command: "Cancel train 1005 for 2 days due to landslide risk.",
    },
    {
      labelKey: "staff.command.preset.restore1005",
      command: "Restore train 1005.",
    },
  ],
};

const ACTION_LABEL_KEYS: Record<ParsedChange["action"], TranslationKey> = {
  close_block: "staff.command.action.close_block",
  open_block: "staff.command.action.open_block",
  cancel_run: "staff.command.action.cancel_run",
  restore_run: "staff.command.action.restore_run",
  delay_run: "staff.command.action.delay_run",
  add_carriage: "staff.command.action.add_carriage",
  update_fare: "staff.command.action.update_fare",
  generate_runs: "staff.command.action.generate_runs",
  no_change: "staff.command.action.no_change",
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

export function CommandBoxPage() {
  const { locale, t, formatDate, formatDateTime, localizeApiError } = useI18n();
  const [languageOverride, setLanguageOverride] = useState<string | null>(null);
  const [textDraft, setTextDraft] = useState<string | null>(null);
  const [draft, setDraft] = useState<StateChangeRecord | null>(null);
  const [editableChanges, setEditableChanges] = useState<ParsedChange[]>([]);
  const [publishedRecord, setPublishedRecord] = useState<StateChangeRecord | null>(null);

  const language = languageOverride ?? locale;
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

  function targetLabel(svc: ParsedChange["service"], target: string): string {
    return svc === "railways"
      ? t("staff.command.targetTrain", { target })
      : t("staff.command.targetBlock", { target: target.replace("yala-b", "") });
  }

  function changeLabel(change: ParsedChange): string {
    const label = `${targetLabel(change.service, change.target)} ${t(ACTION_LABEL_KEYS[change.action])}`;
    if (!DATED_ACTIONS.has(change.action) || !change.from_date) return label;
    const from = formatDate(change.from_date);
    const to = formatDate(change.to_date ?? change.from_date);
    return from === to ? `${label} ${from}` : t("staff.command.dateRange", { label, from, to });
  }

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
        eyebrow={staff ? `${staff.department} · ${staff.office}` : t("staff.work.loadingWorkspace")}
        title={t("staff.command.title")}
        description={t("staff.command.description")}
        action={
          isWildlife ? (
            <Link to="/staff/park" className={buttonVariants({ variant: "outline" })}>
              {t("staff.command.parkDashboardLink")}
            </Link>
          ) : isRailways ? (
            <Link to="/staff/capacity" className={buttonVariants({ variant: "outline" })}>
              {t("staff.command.trainsCapacityLink")}
            </Link>
          ) : undefined
        }
      />

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <div className="flex min-w-0 flex-col gap-4">
          <Card>
            <CardHeader>
              <CardTitle>{t("staff.command.whatChanged")}</CardTitle>
              <CardDescription>{t("staff.command.languagesDesc")}</CardDescription>
            </CardHeader>
            <form onSubmit={handleInterpret} className="contents">
              <CardContent className="flex flex-col gap-3">
                <ChoiceToggle
                  label={t("common.language")}
                  choices={languages}
                  value={language}
                  onChange={setLanguageOverride}
                />
                {staff && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-muted-foreground">
                      {t("staff.command.presets")}
                    </span>
                    {(PRESETS[service] ?? []).map((preset) => (
                      <Button
                        key={preset.labelKey}
                        type="button"
                        variant="outline"
                        size="xs"
                        onClick={() => {
                          setTextDraft(preset.command);
                          if (draft) setDraft(null);
                        }}
                      >
                        {t(preset.labelKey)}
                      </Button>
                    ))}
                  </div>
                )}
                <Field>
                  <FieldLabel htmlFor="command-text" className="sr-only">
                    {t("staff.command.whatChanged")}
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
                    <AlertDescription>{localizeApiError(interpret.error)}</AlertDescription>
                  </Alert>
                )}
              </CardContent>
              <CardFooter className="gap-3">
                <Button type="submit" variant="outline" disabled={interpret.isPending}>
                  {interpret.isPending && (
                    <Loader2Icon className="animate-spin" aria-hidden="true" />
                  )}
                  {interpret.isPending
                    ? t("staff.command.interpreting")
                    : t("staff.command.interpret")}
                </Button>
                {draft && (
                  <Note>
                    {t("staff.command.interpretedVia", {
                      source:
                        draft.source === "model"
                          ? t("staff.command.govModel")
                          : t("staff.command.ruleParser"),
                    })}
                  </Note>
                )}
              </CardFooter>
            </form>
          </Card>

          {draft && draft.changes.length === 0 && (
            <Alert variant="destructive">
              <AlertTitle>{t("staff.command.couldNotUnderstand")}</AlertTitle>
              <AlertDescription>
                {draft.message ?? t("staff.command.rephraseFallback")}
              </AlertDescription>
            </Alert>
          )}

          {draft && editableChanges.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>{t("staff.command.whatIUnderstood")}</CardTitle>
                <CardDescription>{t("staff.command.checkBeforePublishing")}</CardDescription>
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
                          {t(ACTION_LABEL_KEYS[change.action])}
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
                              <FieldLabel htmlFor={`from-${index}`}>
                                {t("staff.park.from")}
                              </FieldLabel>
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
                              <FieldLabel htmlFor={`to-${index}`}>{t("staff.park.to")}</FieldLabel>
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
                                {t("staff.command.reasonShownPublic")}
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
                    <AlertTitle>{t("staff.command.effectAfterPublishing")}</AlertTitle>
                    <AlertDescription>
                      {draft.effects
                        .map((effect) =>
                          t("staff.command.effectLine", {
                            target: targetLabel(service, effect.target),
                            total: effect.total,
                            unit: isWildlife
                              ? t("staff.command.unitPermits")
                              : t("staff.command.unitBookings"),
                            partner: effect.partner,
                            citizen: effect.citizen,
                          }),
                        )
                        .join(" ")}
                    </AlertDescription>
                  </Alert>
                </CardContent>
              )}
              <CardFooter className="flex-col items-start gap-3">
                {confirmChange.error && (
                  <Alert variant="destructive" className="w-full">
                    <AlertTitle>{t("staff.command.notPublished")}</AlertTitle>
                    <AlertDescription>{localizeApiError(confirmChange.error)}</AlertDescription>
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
                    {t("staff.command.confirmAndPublish")}
                  </Button>
                  <Button
                    type="button"
                    size="lg"
                    variant="outline"
                    onClick={handleCancel}
                    disabled={cancelChange.isPending}
                  >
                    {t("staff.park.cancel")}
                  </Button>
                </div>
              </CardFooter>
            </Card>
          )}

          {publishedRecord && (
            <Alert role="status">
              <AlertTitle className="text-primary">{t("staff.command.published")}</AlertTitle>
              <AlertDescription>
                {publishedRecord.changes.map((item) => item.interpretation).join(" ")}
              </AlertDescription>
            </Alert>
          )}
        </div>

        <aside className="flex min-w-0 flex-col gap-4">
          {isWildlife && (
            <SectionCard
              title={t("staff.command.liveParkTitle")}
              description={t("staff.command.liveStatusDesc")}
            >
              {blocks.data ? (
                <KeyValueList items={parkBlockRows(blocks.data, t)} />
              ) : (
                <Note>
                  {blocks.isPending
                    ? t("staff.work.loadingParkStatus")
                    : t("staff.work.parkStatusUnavailable")}
                </Note>
              )}
            </SectionCard>
          )}
          {isRailways && (
            <SectionCard
              title={t("staff.command.liveTrainTitle")}
              description={t("staff.command.liveStatusDesc")}
            >
              {trains.data ? (
                <KeyValueList items={trainStatusRows(trains.data, t)} />
              ) : (
                <Note>
                  {trains.isPending
                    ? t("staff.work.loadingTrainStatus")
                    : t("staff.work.trainStatusUnavailable")}
                </Note>
              )}
            </SectionCard>
          )}

          <SectionCard title={t("staff.command.recentUpdates")}>
            {(history.data?.length ?? 0) > 0 ? (
              <ItemGroup className="gap-2">
                {history.data?.map((entry) => (
                  <Item key={entry.id} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>{entry.raw_text}</ItemTitle>
                      <ItemDescription className="flex items-center gap-2">
                        <span>{formatDateTime(entry.published_at ?? entry.created_at)}</span>
                        <Badge variant="outline">
                          {entry.source === "manual"
                            ? t("staff.status.manual")
                            : t("staff.status.ai")}
                        </Badge>
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                ))}
              </ItemGroup>
            ) : (
              <Note>
                {history.isPending
                  ? t("staff.command.loadingHistory")
                  : t("staff.command.noUpdatesYet")}
              </Note>
            )}
          </SectionCard>
        </aside>
      </div>
    </StaffPortal>
  );
}
