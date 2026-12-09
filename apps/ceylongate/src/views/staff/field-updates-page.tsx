import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { KeyValueList } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Item, ItemContent, ItemDescription, ItemGroup, ItemTitle } from "@/components/ui/item";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import type { ParsedChange, StateChangeRecord } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { parkBlockRows, trainStatusRows } from "@/lib/park-status";
import {
  useCancelChange,
  useCommandHistory,
  useConfirmChange,
  useFieldConversation,
  useFieldConversations,
  useInterpret,
  useMe,
  useParkStatus,
  useTrainStatus,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { StaffPortal } from "@/views/staff/staff-portal";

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

const STATUS_LABEL_KEYS: Record<StateChangeRecord["status"], TranslationKey> = {
  draft: "staff.updates.statusDraft",
  replaced: "staff.updates.statusReplaced",
  confirmed: "staff.updates.statusConfirmed",
  cancelled: "staff.updates.statusCancelled",
  answered: "staff.updates.statusAnswered",
};

// The assistant's steps the officer sees; checks and guardrails stay out of the way.
const STEP_LABEL_KEYS: Record<string, TranslationKey> = {
  "wildlife.park_status": "staff.updates.step.wildlife.park_status",
  "wildlife.block_bookings": "staff.updates.step.wildlife.block_bookings",
  "wildlife.closure_effect": "staff.updates.step.wildlife.closure_effect",
  "wildlife.pending_refunds": "staff.updates.step.wildlife.pending_refunds",
  "railways.train_runs": "staff.updates.step.railways.train_runs",
  "railways.cancellation_effect": "staff.updates.step.railways.cancellation_effect",
  "railways.network_summary": "staff.updates.step.railways.network_summary",
  "draft.set_change": "staff.updates.step.draft.set_change",
  "draft.remove_change": "staff.updates.step.draft.remove_change",
  "draft.discard": "staff.updates.step.draft.discard",
};

/** Statuses worth a badge: an answer or an open draft needs none. */
function settled(status: StateChangeRecord["status"]): boolean {
  return status !== "draft" && status !== "answered";
}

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

/**
 * Field updates: the officer tells the assistant what changed or asks about their park or
 * trains. It looks things up and keeps a draft; only the officer's Confirm publishes.
 */
export function FieldUpdatesPage() {
  const { t, formatDate, formatDateTime, localizeApiError } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();
  const conversationId = searchParams.get("c");
  const [text, setText] = useState("");
  // Officer edits to a draft before publishing, keyed by draft ID.
  const [edits, setEdits] = useState<Record<string, ParsedChange[]>>({});
  const scrollRef = useRef<HTMLDivElement>(null);

  const staff = useMe().data?.staff;
  const isWildlife = staff?.department_id === "wildlife";
  const isRailways = staff?.department_id === "railways";
  const blocks = useParkStatus(isWildlife);
  const trains = useTrainStatus(isRailways);
  const conversations = useFieldConversations();
  const thread = useFieldConversation(conversationId);
  const history = useCommandHistory();
  const interpret = useInterpret();
  const confirmChange = useConfirmChange();
  const cancelChange = useCancelChange();

  const messages = conversationId ? (thread.data ?? []) : [];
  const pendingText = interpret.isPending ? interpret.variables?.text : null;

  // Keep the newest message in view inside the chat pane (the page itself does not scroll).
  useEffect(() => {
    const pane = scrollRef.current;
    if (pane) pane.scrollTo({ top: pane.scrollHeight, behavior: "smooth" });
  }, [messages.length, pendingText, thread.dataUpdatedAt]);

  function openConversation(id: string | null) {
    setSearchParams(id ? { c: id } : {});
    setText("");
    interpret.reset();
    confirmChange.reset();
  }

  function send(event?: FormEvent) {
    event?.preventDefault();
    const message = text.trim();
    if (message.length < 3 || interpret.isPending) return;
    confirmChange.reset();
    interpret.mutate(
      { text: message, conversation_id: conversationId },
      {
        onSuccess: (record) => {
          setText("");
          if (record.conversation_id && record.conversation_id !== conversationId) {
            setSearchParams({ c: record.conversation_id });
          }
        },
      },
    );
  }

  function onComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  }

  function changesOf(record: StateChangeRecord): ParsedChange[] {
    return edits[record.id] ?? record.changes;
  }

  function editChange(
    record: StateChangeRecord,
    index: number,
    patch: Partial<ParsedChange> | null,
  ) {
    const current = changesOf(record);
    const next =
      patch === null
        ? current.filter((_, idx) => idx !== index)
        : current.map((item, idx) => (idx === index ? { ...item, ...patch } : item));
    setEdits((all) => ({ ...all, [record.id]: next }));
  }

  function targetLabel(target: string): string {
    if (/^\d{4}$/.test(target)) return t("staff.command.targetTrain", { target });
    return t("staff.command.targetBlock", { target: target.replace(/^[a-z]+-b/, "") });
  }

  function changeLabel(change: ParsedChange): string {
    const label = `${targetLabel(change.target)} ${t(ACTION_LABEL_KEYS[change.action])}`;
    const extras = [
      change.action === "delay_run" && change.delay_minutes
        ? t("staff.updates.minutes", { count: change.delay_minutes })
        : null,
      change.action === "add_carriage" && change.seats
        ? t("staff.updates.seats", { count: change.seats })
        : null,
      change.action === "update_fare" && change.fare_lkr
        ? `${change.travel_class ?? ""} LKR ${change.fare_lkr}`.trim()
        : null,
    ].filter(Boolean);
    const detail = extras.length ? ` · ${extras.join(" · ")}` : "";
    if (!DATED_ACTIONS.has(change.action) || !change.from_date) return `${label}${detail}`;
    const from = formatDate(change.from_date);
    const to = formatDate(change.to_date ?? change.from_date);
    const dated =
      from === to ? `${label} · ${from}` : t("staff.command.dateRange", { label, from, to });
    return `${dated}${detail}`;
  }

  // The draft still open in this conversation; later questions leave it in place.
  const openDraftId = messages.findLast(
    (record) => record.status === "draft" && record.changes.length > 0,
  )?.id;

  function stepsLine(record: StateChangeRecord): string | null {
    const labels = record.steps
      .filter((step) => step.status === "ok" && STEP_LABEL_KEYS[step.tool])
      .map((step) => {
        const label = t(STEP_LABEL_KEYS[step.tool]);
        return step.detail && !step.tool.startsWith("draft.") ? `${label} (${step.detail})` : label;
      });
    const unique = [...new Set(labels)];
    return unique.length ? t("staff.updates.checked", { steps: unique.join(" · ") }) : null;
  }

  function renderDraft(record: StateChangeRecord) {
    const changes = changesOf(record);
    const actionable = changes.filter((item) => item.action !== "no_change").length;
    return (
      <Card size="sm" className="w-full border-primary/40">
        <CardContent className="flex flex-col gap-3">
          <p className="text-xs font-semibold tracking-widest text-muted-foreground uppercase">
            {t("staff.command.checkBeforePublishing")}
          </p>
          {changes.map((change, index) => (
            <div
              key={`${change.target}-${index}`}
              className="flex flex-col gap-3 border border-border bg-muted/30 p-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex min-w-0 flex-col gap-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge
                      variant={STOPPING_ACTIONS.has(change.action) ? "destructive" : "outline"}
                    >
                      {t(ACTION_LABEL_KEYS[change.action])}
                    </Badge>
                    <span className="font-medium text-foreground">{changeLabel(change)}</span>
                  </div>
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="xs"
                  aria-label={t("staff.updates.removeChange")}
                  onClick={() => editChange(record, index, null)}
                >
                  {t("staff.updates.remove")}
                </Button>
              </div>
              {DATED_ACTIONS.has(change.action) && (
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field>
                    <FieldLabel htmlFor={`from-${record.id}-${index}`}>
                      {t("staff.park.from")}
                    </FieldLabel>
                    <Input
                      id={`from-${record.id}-${index}`}
                      type="date"
                      value={change.from_date ?? ""}
                      onChange={(event) =>
                        editChange(record, index, { from_date: event.target.value || null })
                      }
                    />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor={`to-${record.id}-${index}`}>
                      {t("staff.park.to")}
                    </FieldLabel>
                    <Input
                      id={`to-${record.id}-${index}`}
                      type="date"
                      value={change.to_date ?? ""}
                      onChange={(event) =>
                        editChange(record, index, { to_date: event.target.value || null })
                      }
                    />
                  </Field>
                  {change.action === "delay_run" && (
                    <Field className="sm:col-span-2">
                      <FieldLabel htmlFor={`delay-${record.id}-${index}`}>
                        {t("staff.updates.delayMinutes")}
                      </FieldLabel>
                      <Input
                        id={`delay-${record.id}-${index}`}
                        type="number"
                        min={1}
                        max={600}
                        value={change.delay_minutes ?? ""}
                        onChange={(event) =>
                          editChange(record, index, {
                            delay_minutes: event.target.value ? Number(event.target.value) : null,
                          })
                        }
                      />
                    </Field>
                  )}
                  {STOPPING_ACTIONS.has(change.action) && (
                    <Field className="sm:col-span-2">
                      <FieldLabel htmlFor={`reason-${record.id}-${index}`}>
                        {t("staff.command.reasonShownPublic")}
                      </FieldLabel>
                      <Input
                        id={`reason-${record.id}-${index}`}
                        value={change.reason ?? ""}
                        onChange={(event) =>
                          editChange(record, index, { reason: event.target.value || null })
                        }
                      />
                    </Field>
                  )}
                </div>
              )}
            </div>
          ))}
          {record.effects.length > 0 && (
            <Alert>
              <AlertTitle>{t("staff.command.effectAfterPublishing")}</AlertTitle>
              <AlertDescription>
                {record.effects
                  .map((effect) =>
                    t("staff.command.effectLine", {
                      target: targetLabel(effect.target),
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
          )}
          {record.warnings.length > 0 && (
            <Alert variant="destructive">
              <AlertTitle>{t("staff.updates.checkTitle")}</AlertTitle>
              <AlertDescription>
                <ul className="list-disc pl-4">
                  {record.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </AlertDescription>
            </Alert>
          )}
          {confirmChange.error && confirmChange.variables?.id === record.id && (
            <Alert variant="destructive">
              <AlertTitle>{t("staff.command.notPublished")}</AlertTitle>
              <AlertDescription>{localizeApiError(confirmChange.error)}</AlertDescription>
            </Alert>
          )}
        </CardContent>
        <CardFooter className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            onClick={() => confirmChange.mutate({ id: record.id, changes })}
            disabled={confirmChange.isPending || actionable === 0}
          >
            {t("staff.command.confirmAndPublish")}
          </Button>
          <Button
            type="button"
            variant="outline"
            onClick={() => cancelChange.mutate({ id: record.id })}
            disabled={cancelChange.isPending}
          >
            {t("staff.updates.discard")}
          </Button>
          <span className="text-xs text-muted-foreground">{t("staff.updates.refineHint")}</span>
        </CardFooter>
      </Card>
    );
  }

  function renderAssistant(record: StateChangeRecord) {
    const said =
      record.reply ??
      (record.changes.length > 0
        ? record.changes.map((item) => item.interpretation).join(" ")
        : (record.message ?? t("staff.command.rephraseFallback")));
    const steps = stepsLine(record);
    return (
      <div className="flex flex-col gap-2 pr-10">
        <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <span className="font-semibold text-foreground">{t("staff.updates.assistant")}</span>
          {settled(record.status) && (
            <Badge variant={record.status === "confirmed" ? "default" : "secondary"}>
              {t(STATUS_LABEL_KEYS[record.status])}
            </Badge>
          )}
        </div>
        <p className="text-sm leading-relaxed whitespace-pre-wrap text-foreground">{said}</p>
        {steps && <p className="text-xs text-muted-foreground">{steps}</p>}
        {record.id === openDraftId && renderDraft(record)}
        {record.status === "confirmed" && record.changes.length > 0 && (
          <div className="flex flex-col gap-1 border-l-2 border-primary pl-3 text-sm text-muted-foreground">
            <ul className="flex flex-col gap-1">
              {record.changes.map((change, index) => (
                <li key={`${change.target}-${index}`}>{changeLabel(change)}</li>
              ))}
            </ul>
            {record.published_at && (
              <span className="text-xs">
                {t("staff.updates.publishedAt", { time: formatDateTime(record.published_at) })}
              </span>
            )}
          </div>
        )}
      </div>
    );
  }

  function renderOfficer(message: string, when?: string) {
    return (
      <div className="flex flex-col items-end gap-1 pl-16">
        <span className="text-xs text-muted-foreground">
          {t("staff.updates.you")}
          {when ? ` · ${formatDateTime(when)}` : ""}
        </span>
        <div className="max-w-full bg-primary px-3.5 py-2 text-sm leading-relaxed whitespace-pre-wrap text-primary-foreground">
          {message}
        </div>
      </div>
    );
  }

  const activeConversation = conversations.data?.find((item) => item.id === conversationId);

  return (
    <StaffPortal viewportFit>
      <h1 className="sr-only">{t("staff.command.title")}</h1>

      <div className="grid gap-4 lg:min-h-0 lg:flex-1 lg:grid-cols-[minmax(0,1fr)_360px]">
        <section
          aria-label={t("staff.command.title")}
          className="flex h-[calc(100dvh-6rem)] min-h-[28rem] flex-col border border-border bg-card lg:h-auto lg:min-h-0"
        >
          <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-2.5">
            <div className="flex min-w-0 items-center gap-2">
              <span className="truncate text-sm font-semibold text-foreground">
                {activeConversation?.title ?? t("staff.updates.newConversation")}
              </span>
              {activeConversation && settled(activeConversation.status) && (
                <Badge
                  variant={activeConversation.status === "confirmed" ? "default" : "secondary"}
                >
                  {t(STATUS_LABEL_KEYS[activeConversation.status])}
                </Badge>
              )}
            </div>
            {conversationId && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => openConversation(null)}
              >
                {t("staff.updates.newConversation")}
              </Button>
            )}
          </div>

          <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto" aria-live="polite">
            <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col gap-6 px-4 py-6">
              {messages.length === 0 && !pendingText && (!conversationId || !thread.isPending) && (
                <div className="m-auto flex max-w-md flex-col items-center gap-2 text-center">
                  <p className="text-base font-semibold text-foreground">
                    {t("staff.updates.emptyTitle")}
                  </p>
                  <p className="text-sm text-muted-foreground">{t("staff.updates.emptyBody")}</p>
                </div>
              )}
              {conversationId && thread.isPending && (
                <Note>{t("staff.updates.loadingConversation")}</Note>
              )}
              {thread.isError && <Note>{localizeApiError(thread.error)}</Note>}
              {messages.map((record) => (
                <div key={record.id} className="flex flex-col gap-4">
                  {renderOfficer(record.raw_text, record.created_at)}
                  {renderAssistant(record)}
                </div>
              ))}
              {pendingText && (
                <div className="flex flex-col gap-4">
                  {renderOfficer(pendingText)}
                  <div className="flex flex-col gap-1">
                    <span className="text-xs font-semibold text-foreground">
                      {t("staff.updates.assistant")}
                    </span>
                    <span className="animate-pulse text-sm text-muted-foreground">
                      {t("staff.updates.drafting")}
                    </span>
                  </div>
                </div>
              )}
            </div>
          </div>

          <form onSubmit={send} className="border-t border-border bg-background/60 px-4 py-3">
            <div className="mx-auto flex w-full max-w-3xl flex-col gap-2">
              {interpret.error && (
                <Alert variant="destructive">
                  <AlertDescription>{localizeApiError(interpret.error)}</AlertDescription>
                </Alert>
              )}
              <label htmlFor="field-update-text" className="sr-only">
                {t("staff.command.whatChanged")}
              </label>
              <div className="flex items-end gap-2 border border-input bg-background p-1.5 focus-within:border-ring focus-within:ring-2 focus-within:ring-ring/30">
                <Textarea
                  id="field-update-text"
                  rows={1}
                  maxLength={1000}
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  onKeyDown={onComposerKey}
                  placeholder={
                    isRailways
                      ? t("staff.updates.placeholderRailways")
                      : t("staff.updates.placeholderWildlife")
                  }
                  className="[field-sizing:content] max-h-40 min-h-9 flex-1 resize-none border-0 bg-transparent px-2 py-1.5 text-sm shadow-none focus-visible:border-0 focus-visible:ring-0"
                />
                <Button
                  type="submit"
                  size="sm"
                  disabled={interpret.isPending || text.trim().length < 3}
                >
                  {t("staff.updates.send")}
                </Button>
              </div>
              <p className="text-xs text-muted-foreground">{t("staff.updates.composerHint")}</p>
            </div>
          </form>
        </section>

        <aside className="flex min-h-0 flex-col border border-border bg-card">
          <Tabs defaultValue="conversations" className="flex min-h-0 flex-1 flex-col gap-0">
            <div className="border-b border-border p-2">
              <TabsList className="grid w-full grid-cols-3">
                <TabsTrigger value="conversations" className="min-w-0 px-1.5 text-[11px]">
                  {t("staff.updates.tabConversations")}
                </TabsTrigger>
                <TabsTrigger value="live" className="min-w-0 px-1.5 text-[11px]">
                  {t("staff.updates.tabLive")}
                </TabsTrigger>
                <TabsTrigger value="published" className="min-w-0 px-1.5 text-[11px]">
                  {t("staff.updates.tabPublished")}
                </TabsTrigger>
              </TabsList>
            </div>

            <TabsContent
              value="conversations"
              className="flex max-h-[60dvh] min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3 lg:max-h-none"
            >
              <Button
                type="button"
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => openConversation(null)}
              >
                {t("staff.updates.newConversation")}
              </Button>
              {(conversations.data?.length ?? 0) > 0 ? (
                <ItemGroup className="gap-1">
                  {conversations.data?.map((item) => (
                    <Item
                      key={item.id}
                      variant={item.id === conversationId ? "outline" : "muted"}
                      size="sm"
                      render={
                        <button
                          type="button"
                          onClick={() => openConversation(item.id)}
                          aria-current={item.id === conversationId ? "true" : undefined}
                        />
                      }
                      className={cn(
                        "w-full text-left",
                        item.id === conversationId && "border-primary",
                      )}
                    >
                      <ItemContent>
                        <ItemTitle className="line-clamp-1 tracking-normal normal-case">
                          {item.title}
                        </ItemTitle>
                        <ItemDescription className="flex items-center gap-2">
                          <span>{formatDateTime(item.updated_at)}</span>
                          {item.status !== "answered" && (
                            <Badge variant={item.status === "confirmed" ? "default" : "secondary"}>
                              {t(STATUS_LABEL_KEYS[item.status])}
                            </Badge>
                          )}
                        </ItemDescription>
                      </ItemContent>
                    </Item>
                  ))}
                </ItemGroup>
              ) : (
                <Note>
                  {conversations.isPending
                    ? t("staff.updates.loadingConversations")
                    : t("staff.updates.noConversations")}
                </Note>
              )}
            </TabsContent>

            <TabsContent
              value="live"
              className="flex max-h-[60dvh] min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-4 lg:max-h-none"
            >
              <p className="text-xs text-muted-foreground">{t("staff.command.liveStatusDesc")}</p>
              {isWildlife &&
                (blocks.data ? (
                  <KeyValueList items={parkBlockRows(blocks.data, t)} />
                ) : (
                  <Note>
                    {blocks.isPending
                      ? t("staff.work.loadingParkStatus")
                      : t("staff.work.parkStatusUnavailable")}
                  </Note>
                ))}
              {isRailways &&
                (trains.data ? (
                  <KeyValueList items={trainStatusRows(trains.data, t)} />
                ) : (
                  <Note>
                    {trains.isPending
                      ? t("staff.work.loadingTrainStatus")
                      : t("staff.work.trainStatusUnavailable")}
                  </Note>
                ))}
              {isWildlife ? (
                <Link
                  to="/staff/park"
                  className={cn(buttonVariants({ variant: "outline", size: "sm" }), "mt-2 w-full")}
                >
                  {t("staff.command.parkDashboardLink")}
                </Link>
              ) : isRailways ? (
                <Link
                  to="/staff/capacity"
                  className={cn(buttonVariants({ variant: "outline", size: "sm" }), "mt-2 w-full")}
                >
                  {t("staff.command.trainsCapacityLink")}
                </Link>
              ) : null}
            </TabsContent>

            <TabsContent
              value="published"
              className="flex max-h-[60dvh] min-h-0 flex-1 flex-col gap-2 overflow-y-auto p-3 lg:max-h-none"
            >
              {(history.data?.length ?? 0) > 0 ? (
                <ItemGroup className="gap-2">
                  {history.data?.map((entry) => (
                    <Item key={entry.id} variant="muted" size="sm">
                      <ItemContent>
                        <ItemTitle className="line-clamp-2 tracking-normal normal-case">
                          {entry.changes.map((change) => changeLabel(change)).join(" · ") ||
                            entry.raw_text}
                        </ItemTitle>
                        <ItemDescription className="flex flex-wrap items-center gap-2">
                          <span>
                            {[
                              entry.officer_name,
                              formatDateTime(entry.published_at ?? entry.created_at),
                            ]
                              .filter(Boolean)
                              .join(" · ")}
                          </span>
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
            </TabsContent>
          </Tabs>
        </aside>
      </div>
    </StaffPortal>
  );
}
