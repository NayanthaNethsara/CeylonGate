import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useVoiceRecorder, type RecordedAudio } from "@/hooks/use-voice-recorder";
import { ApiError, type PendingBooking } from "@/lib/api";
import type { AssistedReceipt, AssistedSessionView } from "@/lib/api/staff";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";
import { detectLocale } from "@/lib/i18n/detect";
import { LOCALE_META } from "@/lib/i18n/types";
import {
  useAccessToken,
  useAssistSpeakVoice,
  useAssistTranscribeVoice,
  useAssistedCancel,
  useAssistedConfirm,
  useAssistedSession,
  useAssistedTurn,
  useCurrentAssistedSession,
  useEndAssistedSession,
  useStartAssistedSession,
  useVerifyAssistedSession,
} from "@/lib/queries";
import { AssistantComposer } from "@/views/citizen/assistant/composer";
import { MessageList } from "@/views/citizen/assistant/message-list";
import { PendingPlanCard } from "@/views/citizen/assistant/pending-plan-card";
import { messagesToEntries, type PlanOutcome } from "@/views/citizen/assistant/types";
import { StaffPortal } from "@/views/staff/staff-portal";

export function AssistCitizenPage() {
  const { locale, t, formatDateTime, localizeApiError } = useI18n();
  const token = useAccessToken();

  const [nic, setNic] = useState("");
  const [method, setMethod] = useState<"sms_otp" | "nic_in_person">("sms_otp");
  const [reason, setReason] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [assistId, setAssistId] = useState<string | null>(null);
  const [localSession, setLocalSession] = useState<AssistedSessionView | null>(null);
  const [nowMs, setNowMs] = useState(() => Date.now());
  const [largeText, setLargeText] = useState(true);
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [outcomes, setOutcomes] = useState<PlanOutcome[]>([]);
  const [speechNote, setSpeechNote] = useState<string | null>(null);
  const [readingAloud, setReadingAloud] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  // After a reload, the counter session this officer left open comes back.
  const currentSession = useCurrentAssistedSession();
  const sessionQuery = useAssistedSession(assistId ?? currentSession.data?.id ?? null);
  const startMutation = useStartAssistedSession();
  const verifyMutation = useVerifyAssistedSession();
  const turnMutation = useAssistedTurn();
  const confirmMutation = useAssistedConfirm();
  const cancelMutation = useAssistedCancel();
  const endMutation = useEndAssistedSession();
  const transcribeVoice = useAssistTranscribeVoice();
  const speakVoice = useAssistSpeakVoice();

  const session = sessionQuery.data ?? localSession;
  const sessionStatus = session?.status;
  const secondsLeft =
    sessionStatus === "active" && session
      ? Math.max(0, Math.floor((Date.parse(session.expires_at) - nowMs) / 1000))
      : 0;
  const active = sessionStatus === "active" && secondsLeft > 0;
  const entries = session?.chat ? messagesToEntries(session.chat.messages) : [];
  // The language follows what the citizen says, never the officer's screen.
  const lastQuestion = [...entries].reverse().find((item) => item.kind === "turn");
  const talkLocale =
    lastQuestion && lastQuestion.kind === "turn" ? detectLocale(lastQuestion.question) : locale;

  useEffect(() => {
    if (sessionStatus !== "active") return;
    const timer = window.setInterval(() => {
      setNowMs(Date.now());
    }, 1000);
    return () => window.clearInterval(timer);
  }, [sessionStatus]);

  function handleVoiceCapture(audio: RecordedAudio | null) {
    if (!audio) {
      setSpeechNote(t("assistant.voiceCaptureFailed"));
      return;
    }
    transcribeVoice.mutate(
      { audio_base64: audio.audioBase64, mime_type: audio.mimeType, language: talkLocale },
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
          setSpeechNote(
            error instanceof ApiError && error.status === 503
              ? t("assistant.voiceUnavailable")
              : localizeApiError(error),
          );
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
  } = useVoiceRecorder(handleVoiceCapture);

  const pending = session?.chat?.pending ?? [];
  const receipts: AssistedReceipt[] = session?.receipts ?? [];
  const latestEntry = [...entries]
    .reverse()
    .find(
      (item) =>
        (item.kind === "turn" && Boolean(item.reply)) ||
        (item.kind === "system" && Boolean(item.content)),
    );
  const latestReply = latestEntry
    ? latestEntry.kind === "turn"
      ? latestEntry.reply
      : latestEntry.content
    : "";

  // Keep the newest message in view inside the chat pane; the page itself does not scroll.
  const chatSize = session?.chat?.messages.length ?? 0;
  useEffect(() => {
    const pane = scrollRef.current;
    if (pane) pane.scrollTo({ top: pane.scrollHeight, behavior: "smooth" });
  }, [chatSize, pendingQuestion, pending.length, outcomes.length]);

  function resetCounter() {
    void currentSession.refetch();
    setAssistId(null);
    setLocalSession(null);
    setOtpCode("");
    setDraft("");
    setPendingQuestion(null);
    setOutcomes([]);
    setSpeechNote(null);
  }

  function handleStart(event: FormEvent) {
    event.preventDefault();
    startMutation.mutate(
      {
        nic: nic.trim(),
        verification_method: method,
        in_person_reason: method === "nic_in_person" ? reason.trim() : undefined,
      },
      {
        onSuccess: (created) => {
          setAssistId(created.id);
          setLocalSession(created);
          setOutcomes([]);
          setOtpCode("");
        },
      },
    );
  }

  function handleVerify(event: FormEvent) {
    event.preventDefault();
    if (!session) return;
    verifyMutation.mutate(
      { sessionId: session.id, code: otpCode.trim() },
      {
        onSuccess: (verified) => {
          setLocalSession(verified);
          void sessionQuery.refetch();
        },
      },
    );
  }

  function sendMessage(raw: string) {
    const message = raw.trim();
    if (!session || !active || !message || !token || turnMutation.isPending) return;
    setPendingQuestion(message);
    setDraft("");
    turnMutation.mutate(
      { sessionId: session.id, message, language: detectLocale(message) },
      {
        onSuccess: () => {
          setPendingQuestion(null);
          void sessionQuery.refetch();
        },
        onError: () => {
          setPendingQuestion(null);
          setDraft(message);
        },
      },
    );
  }

  function handleSubmitTurn(event: FormEvent) {
    event.preventDefault();
    sendMessage(draft);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter") {
      event.preventDefault();
      if (event.nativeEvent.isComposing || event.nativeEvent.keyCode === 229) return;
      sendMessage(draft);
    }
  }

  function handleConfirm(booking: PendingBooking) {
    if (!session || !active) return;
    confirmMutation.mutate(
      { sessionId: session.id, bookingId: booking.id },
      {
        onSuccess: (data) => {
          setOutcomes((prev) => [
            ...prev,
            {
              id: booking.id,
              summary: booking.summary,
              kind: "booked",
              result: data.result,
            },
          ]);
          void sessionQuery.refetch();
        },
      },
    );
  }

  function handleCancel(booking: PendingBooking) {
    if (!session || !active) return;
    cancelMutation.mutate(
      { sessionId: session.id, bookingId: booking.id },
      { onSuccess: () => void sessionQuery.refetch() },
    );
  }

  async function toggleListening() {
    if (isRecording) {
      const audio = await stopRecording();
      handleVoiceCapture(audio);
      return;
    }
    if (!voiceSupported) {
      setSpeechNote(t("assistant.voiceUnsupported"));
      return;
    }
    setSpeechNote(null);
    try {
      await startRecording();
    } catch {
      setSpeechNote(t("assistant.voiceCaptureFailed"));
    }
  }

  function toggleReadAloud() {
    if (typeof window === "undefined" || !latestReply) return;
    if (readingAloud) {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current = null;
      }
      setReadingAloud(false);
      return;
    }
    const replyLocale = detectLocale(latestReply);
    const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
    const voices = synth ? synth.getVoices() : [];
    const hasNative =
      Boolean(synth) &&
      (voices.some((voice) => voice.lang.toLowerCase().startsWith(replyLocale)) ||
        (replyLocale === "en" && voices.length > 0));
    if (synth && hasNative) {
      synth.cancel();
      const utterance = new SpeechSynthesisUtterance(latestReply);
      utterance.lang = LOCALE_META[replyLocale].speechLang;
      utterance.onend = () => setReadingAloud(false);
      utterance.onerror = () => setReadingAloud(false);
      setReadingAloud(true);
      synth.speak(utterance);
      return;
    }
    setReadingAloud(true);
    speakVoice.mutate(
      { text: latestReply, language: replyLocale },
      {
        onSuccess: (audio) => {
          const player = new Audio(`data:${audio.mime_type};base64,${audio.audio_base64}`);
          audioRef.current = player;
          player.onended = () => {
            audioRef.current = null;
            setReadingAloud(false);
          };
          player.onerror = () => {
            audioRef.current = null;
            setReadingAloud(false);
          };
          void player.play().catch(() => {
            audioRef.current = null;
            setReadingAloud(false);
          });
        },
        onError: (error) => {
          setReadingAloud(false);
          setSpeechNote(localizeApiError(error));
        },
      },
    );
  }

  /** Print the receipts alone, on a clean sheet, not the whole screen. */
  function printReceipts() {
    if (!session) return;
    const escape = (value: string) =>
      value.replace(
        /[&<>"']/g,
        (char) =>
          ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char] ?? char,
      );
    const rows = receipts
      .map(
        (receipt) =>
          `<li><strong>${escape(receipt.reference)}</strong> (${escape(receipt.status)})<br>` +
          `<small>${escape(
            t("staff.assist.receiptMeta", {
              id: receipt.receipt_id,
              officer: receipt.officer_name,
              time: formatDateTime(receipt.issued_at),
            }),
          )}</small></li>`,
      )
      .join("");
    const sheet = window.open("", "_blank", "width=480,height=640");
    if (!sheet) return;
    sheet.document.write(
      `<!doctype html><html><head><title>${escape(t("staff.assist.receiptsTitle"))}</title>` +
        "<style>body{font:14px/1.5 system-ui,sans-serif;margin:24px}h1{font-size:18px}" +
        "ul{padding:0;list-style:none}li{border-top:1px solid #ccc;padding:10px 0}</style>" +
        `</head><body><h1>CeylonGate · ${escape(t("staff.assist.receiptsTitle"))}</h1>` +
        `<p>${escape(session.citizen_name ?? "")}</p><ul>${rows}</ul></body></html>`,
    );
    sheet.document.close();
    sheet.focus();
    sheet.print();
  }

  const mins = Math.floor(secondsLeft / 60);
  const secs = secondsLeft % 60;
  const inSession = Boolean(session && session.status !== "pending_otp");

  return (
    <StaffPortal viewportFit={inSession}>
      {inSession ? (
        <h1 className="sr-only">{t("staff.assist.title")}</h1>
      ) : (
        <PageHeader
          eyebrow={t("staff.assist.eyebrow")}
          title={t("staff.assist.title")}
          description={t("staff.assist.description")}
        />
      )}

      {!session && (
        <SectionCard title={t("staff.assist.startTitle")} description={t("staff.assist.startDesc")}>
          <form onSubmit={handleStart} className="flex max-w-xl flex-col gap-4">
            {startMutation.error && (
              <Alert variant="destructive" role="alert">
                <AlertDescription>{localizeApiError(startMutation.error)}</AlertDescription>
              </Alert>
            )}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="assist-nic">{t("staff.assist.nicLabel")}</Label>
              <Input
                id="assist-nic"
                value={nic}
                onChange={(event) => setNic(event.target.value)}
                placeholder={t("staff.assist.nicPlaceholder")}
                required
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <span className="text-sm font-medium">{t("staff.assist.methodLabel")}</span>
              <ChoiceToggle<"sms_otp" | "nic_in_person">
                label={t("staff.assist.methodLabel")}
                value={method}
                onChange={setMethod}
                choices={[
                  { value: "sms_otp", label: t("staff.assist.methodSms") },
                  { value: "nic_in_person", label: t("staff.assist.methodNic") },
                ]}
              />
            </div>
            {method === "nic_in_person" && (
              <>
                <Alert>
                  <AlertDescription>{t("staff.assist.flaggedWarning")}</AlertDescription>
                </Alert>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="assist-reason">{t("staff.assist.reasonLabel")}</Label>
                  <Input
                    id="assist-reason"
                    value={reason}
                    onChange={(event) => setReason(event.target.value)}
                    placeholder={t("staff.assist.reasonPlaceholder")}
                    required
                    minLength={5}
                  />
                </div>
              </>
            )}
            <Button type="submit" className="self-start" disabled={startMutation.isPending}>
              {startMutation.isPending ? t("staff.assist.starting") : t("staff.assist.startButton")}
            </Button>
          </form>
        </SectionCard>
      )}

      {session && session.status === "pending_otp" && (
        <SectionCard title={t("staff.assist.otpTitle")} description={t("staff.assist.otpDesc")}>
          <form onSubmit={handleVerify} className="flex max-w-md flex-col gap-4">
            {verifyMutation.error && (
              <Alert variant="destructive" role="alert">
                <AlertDescription>{localizeApiError(verifyMutation.error)}</AlertDescription>
              </Alert>
            )}
            {session.demo_code && (
              <Note>{t("staff.assist.demoCode", { code: session.demo_code })}</Note>
            )}
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="assist-otp">{t("staff.assist.otpLabel")}</Label>
              <Input
                id="assist-otp"
                inputMode="numeric"
                value={otpCode}
                onChange={(event) => setOtpCode(event.target.value)}
                placeholder="123456"
                required
              />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={verifyMutation.isPending}>
                {verifyMutation.isPending
                  ? t("staff.assist.verifying")
                  : t("staff.assist.verifyButton")}
              </Button>
              <Button
                type="button"
                variant="outline"
                disabled={endMutation.isPending}
                onClick={() =>
                  // End it on the server too, or the waiting session would come back on reload.
                  endMutation.mutate({ sessionId: session.id }, { onSettled: resetCounter })
                }
              >
                {t("common.cancel")}
              </Button>
            </div>
          </form>
        </SectionCard>
      )}

      {session && inSession && (
        <div className="grid gap-4 lg:min-h-0 lg:flex-1 lg:grid-cols-[minmax(0,1fr)_340px]">
          <section
            aria-label={t("staff.assist.title")}
            className="flex h-[calc(100dvh-6rem)] min-h-[28rem] flex-col border border-border bg-card lg:h-auto lg:min-h-0"
          >
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border px-4 py-2.5">
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                <span className="truncate text-sm font-semibold text-foreground">
                  {t("staff.assist.activeBanner", { name: session.citizen_name ?? "" })}
                </span>
                {session.flagged_for_review && (
                  <Badge variant="destructive">{t("staff.assist.flaggedBadge")}</Badge>
                )}
                {active && (
                  <Badge variant="secondary" className="tabular-nums">
                    {t("staff.assist.timeLeft", {
                      minutes: mins,
                      seconds: String(secs).padStart(2, "0"),
                    })}
                  </Badge>
                )}
              </div>
              <div className="flex items-center gap-2">
                {active && (
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    aria-pressed={largeText}
                    onClick={() => setLargeText((value) => !value)}
                  >
                    {largeText ? t("staff.assist.largeTextOn") : t("staff.assist.largeTextOff")}
                  </Button>
                )}
                {active && (
                  <Button
                    type="button"
                    size="sm"
                    variant="destructive"
                    disabled={endMutation.isPending}
                    onClick={() =>
                      endMutation.mutate(
                        { sessionId: session.id },
                        { onSuccess: (ended) => setLocalSession(ended) },
                      )
                    }
                  >
                    {t("staff.assist.endSession")}
                  </Button>
                )}
              </div>
            </div>

            {/* Once the session ends the conversation is cleared from the screen,
                so the next person at the counter never sees it. Receipts stay. */}
            {active ? (
              <>
                <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto" aria-live="polite">
                  <div
                    className={cn(
                      "mx-auto flex min-h-full w-full max-w-3xl flex-col gap-4 px-4 py-6",
                      largeText && "text-base sm:text-lg",
                    )}
                  >
                    {entries.length === 0 && !pendingQuestion ? (
                      <div className="m-auto flex max-w-md flex-col items-center gap-2 text-center">
                        <p className="text-base font-semibold text-foreground">
                          {t("staff.assist.emptyTitle")}
                        </p>
                        <p className="text-sm text-muted-foreground">
                          {t("staff.assist.emptyBody")}
                        </p>
                      </div>
                    ) : (
                      <MessageList
                        entries={entries}
                        pendingUserMessage={pendingQuestion}
                        isThinking={turnMutation.isPending}
                        readingAloud={readingAloud}
                        onSelectStarter={(_lang, prompt) => sendMessage(prompt)}
                        onToggleReadAloud={toggleReadAloud}
                      />
                    )}

                    <PendingPlanCard
                      pending={pending}
                      outcomes={outcomes}
                      planError={confirmMutation.error ?? cancelMutation.error}
                      planBusy={confirmMutation.isPending || cancelMutation.isPending}
                      confirmingBookingId={
                        confirmMutation.isPending ? confirmMutation.variables?.bookingId : undefined
                      }
                      onConfirm={handleConfirm}
                      onCancel={handleCancel}
                    />

                    {turnMutation.error && (
                      <Alert variant="destructive" role="alert">
                        <AlertDescription>{localizeApiError(turnMutation.error)}</AlertDescription>
                      </Alert>
                    )}
                    {speechNote && (
                      <Alert>
                        <AlertDescription>{speechNote}</AlertDescription>
                      </Alert>
                    )}
                  </div>
                </div>

                <div className="border-t border-border p-3">
                  <AssistantComposer
                    draft={draft}
                    hasToken={Boolean(token)}
                    isRecording={isRecording}
                    elapsedSeconds={elapsedSeconds}
                    isTranscribing={transcribeVoice.isPending}
                    isSending={turnMutation.isPending}
                    onDraftChange={setDraft}
                    onSubmit={handleSubmitTurn}
                    onKeyDown={handleKeyDown}
                    onToggleListening={() => void toggleListening()}
                  />
                </div>
              </>
            ) : (
              <div className="flex flex-1 items-center justify-center p-6">
                <div className="flex max-w-md flex-col items-center gap-3 text-center">
                  <p className="text-base font-semibold text-foreground">
                    {t("staff.assist.endedTitle")}
                  </p>
                  <p className="text-sm text-muted-foreground">{t("staff.assist.sessionEnded")}</p>
                  <Button type="button" onClick={resetCounter}>
                    {t("staff.assist.newCitizen")}
                  </Button>
                </div>
              </div>
            )}
          </section>

          <aside className="flex min-w-0 flex-col gap-4 lg:min-h-0 lg:overflow-y-auto">
            <SectionCard
              title={t("staff.assist.receiptsTitle")}
              description={t("staff.assist.receiptsDesc")}
              action={
                receipts.length > 0 ? (
                  <Button type="button" size="sm" variant="outline" onClick={printReceipts}>
                    {t("staff.assist.printReceipts")}
                  </Button>
                ) : undefined
              }
            >
              {receipts.length === 0 ? (
                <Note>{t("staff.assist.noReceipts")}</Note>
              ) : (
                <ul className="flex flex-col divide-y divide-border/60">
                  {receipts.map((receipt) => (
                    <li key={receipt.receipt_id} className="flex flex-col gap-1 py-3 first:pt-0">
                      <span className="font-mono text-sm font-semibold text-foreground">
                        {receipt.reference} ({receipt.status})
                      </span>
                      <span className="text-xs text-muted-foreground">
                        {t("staff.assist.receiptMeta", {
                          id: receipt.receipt_id,
                          officer: receipt.officer_name,
                          time: formatDateTime(receipt.issued_at),
                        })}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </SectionCard>
            <Note className="border border-border bg-card p-4">
              {t("staff.assist.blockedNotice")}
            </Note>
          </aside>
        </div>
      )}
    </StaffPortal>
  );
}
