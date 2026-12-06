import { useEffect, useState, type FormEvent, type KeyboardEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router";
import {
  ArrowUpIcon,
  Loader2Icon,
  MessageSquareIcon,
  MicIcon,
  PlusIcon,
  SparklesIcon,
  SquareIcon,
  Trash2Icon,
  Volume2Icon,
} from "lucide-react";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  ApiError,
  type CitizenSessionMessage,
  type CitizenSessionView,
  type ConfirmedBooking,
  type PendingBooking,
  type ProtocolTraceItem,
} from "@/lib/api";
import { useVoiceRecorder, type RecordedAudio } from "@/hooks/use-voice-recorder";
import { useI18n } from "@/lib/i18n/context";
import { LOCALE_META, type Locale } from "@/lib/i18n/types";
import {
  useAccessToken,
  useCancelPending,
  useCitizenParkStatus,
  useCitizenSession,
  useCitizenSessions,
  useCitizenTurn,
  useConfirmPending,
  useDeleteCitizenSession,
  useTranscribeCitizenVoice,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const SESSION_STORAGE_KEY = "cg_citizen_session_id";

type ChatEntry =
  | { kind: "turn"; question: string; reply: string; trace: ProtocolTraceItem[] }
  | { kind: "system"; content: string };

function messagesToEntries(messages: CitizenSessionMessage[]): ChatEntry[] {
  const result: ChatEntry[] = [];
  let pendingQuestion: string | null = null;
  for (const msg of messages) {
    if (msg.role === "user") {
      if (pendingQuestion !== null) {
        result.push({ kind: "turn", question: pendingQuestion, reply: "", trace: [] });
      }
      pendingQuestion = msg.content;
    } else if (msg.role === "assistant") {
      result.push({
        kind: "turn",
        question: pendingQuestion ?? "",
        reply: msg.content,
        trace: msg.tool_trace ?? [],
      });
      pendingQuestion = null;
    } else if (msg.role === "system") {
      result.push({ kind: "system", content: msg.content });
    }
  }
  return result;
}

type PlanOutcome =
  | { id: string; summary: string; kind: "booked"; result: ConfirmedBooking }
  | { id: string; summary: string; kind: "gone"; message: string };

const TRACE_LABELS: Record<ProtocolTraceItem["kind"], string> = {
  a2a: "A2A",
  mcp_resource: "MCP",
  mcp_tool: "MCP",
  proposal: "Prepared",
};

function bookingReference(result: ConfirmedBooking, formatCurrency: (n: number) => string): string {
  const permits = result.outcome?.permit_nos;
  const reference = result.pnr
    ? `PNR ${result.pnr}`
    : result.permit_no
      ? `Permit ${result.permit_no}`
      : permits && permits.length > 0
        ? `Permits ${permits.join(", ")}`
        : result.task_id
          ? `${result.state ?? "working"}`
          : (result.status ?? "OK");
  return result.fee_lkr === undefined
    ? reference
    : `${reference} · ${formatCurrency(result.fee_lkr)}`;
}

const STARTERS: { language: Locale; label: string; prompt: string }[] = [
  {
    language: "si",
    label: "සිංහල · ඇල්ල සහ යාල",
    prompt: "ලබන සති අන්තයේ අපි 4 දෙනාට මහනුවර සිට ඇල්ලට දුම්රිය ආසන සහ යාල සෆාරියක් බලන්න.",
  },
  {
    language: "ta",
    label: "தமிழ் · எல்லா & யால",
    prompt: "அடுத்த வாரம் கண்டி முதல் எல்லா ரயில் மற்றும் யால சஃபாரி கிடைக்குமா?",
  },
  {
    language: "en",
    label: "English · Train & Yala",
    prompt:
      "Find Kandy to Ella train seats for 4 citizens tomorrow and check which Yala blocks are open.",
  },
  {
    language: "en",
    label: "English · Group Safari (A2A)",
    prompt: "Request 3 safari jeeps at Yala Block 1 next Sunday for a family group.",
  },
];

export function AssistantPage() {
  const queryClient = useQueryClient();
  const { locale, setLocale, t, formatCurrency, localizeApiError } = useI18n();
  const [speechNote, setSpeechNote] = useState<string | null>(null);
  const [readingAloud, setReadingAloud] = useState(false);
  const [draft, setDraft] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    return window.sessionStorage.getItem(SESSION_STORAGE_KEY) ?? undefined;
  });
  const [outcomes, setOutcomes] = useState<PlanOutcome[]>([]);

  const token = useAccessToken();
  const turnMutation = useCitizenTurn();
  const transcribeVoice = useTranscribeCitizenVoice();
  const parkStatus = useCitizenParkStatus();
  const sessions = useCitizenSessions();
  const sessionQuery = useCitizenSession(sessionId);
  const confirmPending = useConfirmPending();
  const cancelPending = useCancelPending();
  const deleteSession = useDeleteCitizenSession();

  function transcribeAudio(audio: RecordedAudio | null) {
    if (!audio) {
      setSpeechNote(t("assistant.voiceCaptureFailed"));
      return;
    }
    transcribeVoice.mutate(
      { audio_base64: audio.audioBase64, mime_type: audio.mimeType, language: locale },
      {
        onSuccess: (result) => {
          const text = result.transcript.trim();
          if (!text) {
            setSpeechNote(t("assistant.voiceEmpty"));
            return;
          }
          setSpeechNote(null);
          setDraft((prev) => (prev ? `${prev} ${text}` : text));
        },
        onError: (error) => {
          if (error instanceof ApiError && error.status === 503) {
            setSpeechNote(t("assistant.voiceUnavailable"));
            return;
          }
          setSpeechNote(localizeApiError(error));
        },
      },
    );
  }

  const {
    isSupported: voiceSupported,
    isRecording,
    elapsedSeconds,
    startRecording,
    stopRecording,
  } = useVoiceRecorder(transcribeAudio);

  const isSessionNotFound =
    sessionQuery.error instanceof ApiError && sessionQuery.error.status === 404;
  const activeSessionId = isSessionNotFound ? undefined : sessionId;
  const activeSession = isSessionNotFound ? undefined : sessionQuery.data;
  const entries = activeSession ? messagesToEntries(activeSession.messages) : [];
  const pending = activeSession?.pending ?? [];

  const closedBlocks = (parkStatus.data ?? []).filter((block) => block.status === "closed");
  const latestReply = [...entries].reverse().find((item) => item.kind === "turn")?.reply ?? "";

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (activeSessionId && activeSessionId !== "offline") {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, activeSessionId);
    } else {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [activeSessionId]);

  function resetChat() {
    setSessionId(undefined);
    setOutcomes([]);
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }

  function selectSession(id: string) {
    setSessionId(id);
    setOutcomes([]);
  }

  function handleDeleteSession(id: string) {
    deleteSession.mutate(
      { sessionId: id },
      {
        onSuccess: () => {
          if (activeSessionId === id) {
            resetChat();
          }
        },
      },
    );
  }

  function submitMessage(raw: string) {
    const message = raw.trim();
    if (!message || !token || turnMutation.isPending) return;
    turnMutation.mutate(
      { message, language: locale, session_id: activeSessionId },
      {
        onSuccess: (reply) => {
          const now = new Date().toISOString();
          const newUserMsg: CitizenSessionMessage = {
            id: Date.now(),
            role: "user",
            content: message,
            tool_trace: [],
            created_at: now,
          };
          const newAssistantMsg: CitizenSessionMessage = {
            id: Date.now() + 1,
            role: "assistant",
            content: reply.reply,
            tool_trace: reply.tool_trace ?? [],
            created_at: now,
          };
          queryClient.setQueryData<CitizenSessionView>(
            ["citizen-session", reply.session_id],
            (previous) => ({
              session_id: reply.session_id,
              language: locale,
              summary: previous?.summary ?? "",
              messages: [...(previous?.messages ?? []), newUserMsg, newAssistantMsg],
              pending: reply.pending ?? [],
            }),
          );
          setSessionId(reply.session_id);
          setDraft("");
          void queryClient.invalidateQueries({
            queryKey: ["citizen-session", reply.session_id],
          });
        },
      },
    );
  }

  function settlePending(booking: PendingBooking, outcome?: PlanOutcome) {
    if (activeSessionId) {
      queryClient.setQueryData<CitizenSessionView>(
        ["citizen-session", activeSessionId],
        (previous) =>
          previous
            ? {
                ...previous,
                pending: previous.pending.filter((item) => item.id !== booking.id),
              }
            : previous,
      );
    }
    if (outcome) setOutcomes((current) => [...current, outcome]);
  }

  function goneOutcome(booking: PendingBooking, error: Error): PlanOutcome | null {
    if (!(error instanceof ApiError) || error.status !== 404) return null;
    return {
      id: booking.id,
      summary: booking.summary,
      kind: "gone",
      message: localizeApiError(error),
    };
  }

  function confirmBooking(booking: PendingBooking) {
    if (!activeSessionId) return;
    confirmPending.mutate(
      { sessionId: activeSessionId, bookingId: booking.id },
      {
        onSuccess: (result) =>
          settlePending(booking, {
            id: booking.id,
            summary: booking.summary,
            kind: "booked",
            result,
          }),
        onError: (error) => {
          const gone = goneOutcome(booking, error);
          if (gone) settlePending(booking, gone);
        },
      },
    );
  }

  function cancelBooking(booking: PendingBooking) {
    if (!activeSessionId) return;
    cancelPending.mutate(
      { sessionId: activeSessionId, bookingId: booking.id },
      {
        onSuccess: () => settlePending(booking),
        onError: (error) => {
          if (goneOutcome(booking, error)) settlePending(booking);
        },
      },
    );
  }

  const planError = [confirmPending.error, cancelPending.error].find(
    (error) => error && !(error instanceof ApiError && error.status === 404),
  );
  const planBusy = confirmPending.isPending || cancelPending.isPending;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    submitMessage(draft);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) {
        return;
      }
      submitMessage(draft);
    }
  }

  async function toggleListening() {
    if (isRecording) {
      const audio = await stopRecording();
      transcribeAudio(audio);
      return;
    }
    if (!voiceSupported) {
      setSpeechNote(t("assistant.voiceUnsupported"));
      return;
    }
    setSpeechNote(null);
    try {
      await startRecording();
    } catch (error) {
      const isDenied =
        error instanceof Error &&
        (error.name === "NotAllowedError" || error.name === "PermissionDeniedError");
      setSpeechNote(
        isDenied ? t("assistant.voicePermissionDenied") : t("assistant.voiceCaptureFailed"),
      );
    }
  }

  function toggleReadAloud() {
    if (typeof window === "undefined" || !("speechSynthesis" in window) || !latestReply) return;
    if (readingAloud) {
      window.speechSynthesis.cancel();
      setReadingAloud(false);
      return;
    }
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(latestReply);
    utterance.lang = LOCALE_META[locale].speechLang;
    utterance.onend = () => setReadingAloud(false);
    utterance.onerror = () => setReadingAloud(false);
    setReadingAloud(true);
    window.speechSynthesis.speak(utterance);
  }

  const sessionItems = (sessions.data ?? []).map((item) => ({
    value: item.session_id,
    label: item.title,
  }));

  return (
    <CitizenLayout
      viewportFit
      footer={
        <>
          <span>{t("assistant.footerNotice")}</span>
          <span>{t("common.sandboxNotice")}</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex min-h-0 w-full max-w-4xl flex-1 flex-col gap-3 px-4 py-4 sm:px-6 lg:overflow-hidden"
      >
        {(sessionItems.length > 0 || entries.length > 0) && (
          <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border/50 pb-2">
            <div className="flex min-w-0 items-center gap-2">
              {sessionItems.length > 0 && (
                <Select
                  items={sessionItems}
                  value={activeSessionId ?? null}
                  onValueChange={(next) => {
                    if (next) selectSession(next);
                  }}
                >
                  <SelectTrigger
                    size="sm"
                    aria-label={t("assistant.pastChats")}
                    className="h-8 max-w-xs border-b-0 text-xs"
                  >
                    <MessageSquareIcon
                      className="size-3.5 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <SelectValue placeholder={t("assistant.pastChats")} />
                  </SelectTrigger>
                  <SelectContent align="start">
                    {sessionItems.map((item) => (
                      <SelectItem key={item.value} value={item.value}>
                        {item.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
              {activeSessionId && (
                <Button
                  type="button"
                  size="icon-xs"
                  variant="ghost"
                  aria-label={t("assistant.deleteChat")}
                  disabled={deleteSession.isPending}
                  onClick={() => handleDeleteSession(activeSessionId)}
                >
                  <Trash2Icon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                </Button>
              )}
            </div>
            {(entries.length > 0 || activeSessionId) && (
              <Button type="button" size="xs" variant="outline" onClick={resetChat}>
                <PlusIcon className="size-3.5" aria-hidden="true" />
                {t("assistant.newChat")}
              </Button>
            )}
          </div>
        )}

        {closedBlocks.length > 0 && entries.length === 0 && (
          <Alert variant="destructive" className="shrink-0">
            <AlertTitle>{t("assistant.yalaNotice")}</AlertTitle>
            <AlertDescription>
              {closedBlocks
                .map((block) =>
                  t("bookings.closedUntil", {
                    name: block.name,
                    until: block.closed_to ?? t("common.notice"),
                    reason: block.reason ? ` (${block.reason})` : "",
                  }),
                )
                .join(" · ")}
            </AlertDescription>
          </Alert>
        )}

        <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto pr-1">
          {entries.length === 0 ? (
            <Card className="my-auto w-full">
              <CardHeader className="gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex size-8 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                    <SparklesIcon className="size-4" aria-hidden="true" />
                  </span>
                  <Eyebrow>{t("assistant.eyebrow")}</Eyebrow>
                </div>
                <CardTitle className="text-xl leading-snug sm:text-2xl">
                  {t("assistant.heroTitle")}
                </CardTitle>
                <CardDescription>{t("assistant.heroDescription")}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                <div className="flex flex-wrap gap-2">
                  {STARTERS.map((starter) => (
                    <Button
                      key={starter.label}
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setLocale(starter.language);
                        setDraft(starter.prompt);
                      }}
                    >
                      {starter.label}
                    </Button>
                  ))}
                </div>
                <Note className="border-t border-border/50 pt-3">
                  {t("assistant.manualLinkPrefix")}{" "}
                  <Link
                    to="/citizen/services"
                    className="font-medium text-foreground underline underline-offset-4"
                  >
                    {t("assistant.manualLinkLabel")}
                  </Link>
                  .
                </Note>
              </CardContent>
            </Card>
          ) : (
            <div className="flex flex-col gap-5">
              {entries.map((entry, index) =>
                entry.kind === "system" ? (
                  <Alert key={index} className="bg-primary/6">
                    <AlertTitle className="text-primary">{t("assistant.govUpdate")}</AlertTitle>
                    <AlertDescription>{entry.content}</AlertDescription>
                  </Alert>
                ) : (
                  <div key={index} className="flex flex-col gap-3">
                    {entry.question && (
                      <div className="ml-auto max-w-xl bg-primary px-4 py-3 text-primary-foreground">
                        <p className="text-[10px] font-semibold tracking-wider uppercase opacity-75">
                          {t("assistant.you")}
                        </p>
                        <p className="mt-1 text-sm leading-relaxed">{entry.question}</p>
                      </div>
                    )}
                    <div className="mr-auto w-full max-w-2xl border bg-card p-4">
                      <div className="mb-2 flex items-center justify-between gap-2">
                        <Eyebrow className="text-primary">{t("assistant.assistant")}</Eyebrow>
                        {index === entries.length - 1 && (
                          <Button
                            type="button"
                            variant="ghost"
                            size="xs"
                            onClick={toggleReadAloud}
                            className="text-primary"
                          >
                            <Volume2Icon aria-hidden="true" />
                            {readingAloud ? t("assistant.stopReading") : t("assistant.readAloud")}
                          </Button>
                        )}
                      </div>
                      <p className="text-sm leading-relaxed whitespace-pre-line text-foreground">
                        {entry.reply}
                      </p>
                      {entry.trace.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border/40 pt-2.5">
                          {entry.trace.map((item, traceIndex) => (
                            <Badge
                              key={`${item.name}-${traceIndex}`}
                              variant={item.status === "error" ? "destructive" : "secondary"}
                              className="font-mono text-[10px]"
                            >
                              {TRACE_LABELS[item.kind]} · {item.name}
                            </Badge>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                ),
              )}
            </div>
          )}

          {(pending.length > 0 || outcomes.length > 0) && (
            <Card className="bg-primary/[0.04]" aria-live="polite">
              <CardHeader>
                <Eyebrow className="text-primary">{t("assistant.planEyebrow")}</Eyebrow>
                <CardTitle className="text-lg">
                  {pending.length > 0
                    ? t("assistant.planPendingTitle")
                    : t("assistant.planDoneTitle")}
                </CardTitle>
                <CardDescription>{t("assistant.planDescription")}</CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-4">
                {planError && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>{localizeApiError(planError)}</AlertDescription>
                  </Alert>
                )}
                {pending.map((booking) => (
                  <div key={booking.id} className="flex flex-col gap-3 border bg-card p-3.5">
                    <p className="text-[15px] font-medium text-foreground">{booking.summary}</p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        size="lg"
                        className="min-w-36"
                        disabled={planBusy}
                        onClick={() => confirmBooking(booking)}
                      >
                        {confirmPending.isPending &&
                        confirmPending.variables?.bookingId === booking.id
                          ? t("assistant.bookingBusy")
                          : t("assistant.confirmBooking")}
                      </Button>
                      <Button
                        type="button"
                        size="lg"
                        variant="outline"
                        disabled={planBusy}
                        onClick={() => cancelBooking(booking)}
                      >
                        {t("common.cancel")}
                      </Button>
                    </div>
                  </div>
                ))}
                {outcomes.map((outcome) => (
                  <Alert key={outcome.id} role="status">
                    <AlertTitle
                      className={cn("font-mono", outcome.kind === "booked" && "text-primary")}
                    >
                      {outcome.kind === "booked"
                        ? bookingReference(outcome.result, formatCurrency)
                        : t("assistant.noLongerWaiting")}
                    </AlertTitle>
                    <AlertDescription>
                      {outcome.kind === "booked"
                        ? outcome.summary
                        : `${outcome.summary} · ${outcome.message}`}
                    </AlertDescription>
                  </Alert>
                ))}
              </CardContent>
            </Card>
          )}

          {turnMutation.error && (
            <Alert variant="destructive" role="alert">
              <AlertTitle>{t("assistant.errorTitle")}</AlertTitle>
              <AlertDescription>{localizeApiError(turnMutation.error)}</AlertDescription>
            </Alert>
          )}

          {speechNote && (
            <Alert>
              <AlertDescription>{speechNote}</AlertDescription>
            </Alert>
          )}
        </div>

        <form onSubmit={handleSubmit} className="flex shrink-0 flex-col gap-1.5 pt-1">
          <div className="flex items-center gap-2.5 border bg-card p-2 shadow-xs">
            <Button
              type="button"
              size="icon-lg"
              variant={isRecording ? "destructive" : "secondary"}
              aria-label={isRecording ? t("assistant.stopListening") : t("assistant.tapToSpeak")}
              aria-pressed={isRecording}
              disabled={!token || transcribeVoice.isPending}
              onClick={() => void toggleListening()}
              className="size-11 shrink-0"
            >
              {transcribeVoice.isPending ? (
                <Loader2Icon className="size-5 animate-spin" aria-hidden="true" />
              ) : isRecording ? (
                <SquareIcon className="size-4 fill-current" aria-hidden="true" />
              ) : (
                <MicIcon className="size-5" aria-hidden="true" />
              )}
            </Button>
            <div className="min-w-0 flex-1">
              <label htmlFor="ask" className="sr-only">
                {isRecording
                  ? t("assistant.recording", { seconds: elapsedSeconds })
                  : t("assistant.speakOrType")}
              </label>
              <InputGroup className="h-11 border-0 bg-transparent shadow-none ring-0 hover:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:ring-0">
                <InputGroupInput
                  id="ask"
                  name="message"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={
                    isRecording
                      ? t("assistant.recording", { seconds: elapsedSeconds })
                      : t("assistant.inputPlaceholder")
                  }
                  className="text-sm"
                />
                <InputGroupAddon align="inline-end">
                  <InputGroupButton
                    type="submit"
                    variant="default"
                    size="sm"
                    disabled={
                      !token || turnMutation.isPending || transcribeVoice.isPending || !draft.trim()
                    }
                    className="h-8 px-3"
                  >
                    {turnMutation.isPending ? (
                      <Loader2Icon className="animate-spin" aria-hidden="true" />
                    ) : (
                      <ArrowUpIcon aria-hidden="true" />
                    )}
                    {t("assistant.send")}
                  </InputGroupButton>
                </InputGroupAddon>
              </InputGroup>
            </div>
          </div>
          {isRecording && (
            <Note className="px-2 text-destructive">
              {t("assistant.recording", { seconds: elapsedSeconds })}
            </Note>
          )}
          {transcribeVoice.isPending && <Note className="px-2">{t("assistant.transcribing")}</Note>}
          {turnMutation.isPending && (
            <Note className="px-2">{t("assistant.checkingServices")}</Note>
          )}
        </form>
      </main>
    </CitizenLayout>
  );
}
