import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useVoiceRecorder, type RecordedAudio } from "@/hooks/use-voice-recorder";
import { ApiError, type CitizenSessionMessage, type PendingBooking } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { LOCALE_META, type Locale } from "@/lib/i18n/types";
import {
  useAccessToken,
  useCancelPending,
  useCitizenSession,
  useCitizenSessionCache,
  useCitizenSessions,
  useCitizenTurn,
  useConfirmPending,
  useDeleteCitizenSession,
  useSpeakCitizenVoice,
  useTranscribeCitizenVoice,
} from "@/lib/queries";
import { AssistantComposer } from "@/views/citizen/assistant/composer";
import { ChatHistoryPanel } from "@/views/citizen/assistant/history-panel";
import { MessageList } from "@/views/citizen/assistant/message-list";
import { PendingPlanCard } from "@/views/citizen/assistant/pending-plan-card";
import { SessionToolbar } from "@/views/citizen/assistant/session-toolbar";
import { messagesToEntries, type PlanOutcome } from "@/views/citizen/assistant/types";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const SESSION_STORAGE_KEY = "cg_citizen_session_id";
const SIDEBAR_STORAGE_KEY = "cg_assistant_sidebar";

export function AssistantPage() {
  const { locale, setLocale, t, localizeApiError } = useI18n();
  const [speechNote, setSpeechNote] = useState<string | null>(null);
  const [readingAloud, setReadingAloud] = useState(false);
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [desktopHistoryOpen, setDesktopHistoryOpen] = useState(() => {
    if (typeof window === "undefined") return true;
    return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) !== "closed";
  });
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    // A link to a chat (from "Your requests") opens that chat; otherwise the last one open.
    const linked = new URLSearchParams(window.location.search).get("chat");
    return linked ?? window.sessionStorage.getItem(SESSION_STORAGE_KEY) ?? undefined;
  });
  const [outcomes, setOutcomes] = useState<PlanOutcome[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const token = useAccessToken();
  const turnMutation = useCitizenTurn();
  const transcribeVoice = useTranscribeCitizenVoice();
  const speakVoice = useSpeakCitizenVoice();
  const sessions = useCitizenSessions();
  const sessionQuery = useCitizenSession(sessionId);
  const confirmPending = useConfirmPending();
  const cancelPending = useCancelPending();
  const deleteSession = useDeleteCitizenSession();
  const sessionCache = useCitizenSessionCache();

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

  const sessionList = sessions.data ?? [];
  const activeTitle = sessionList.find((item) => item.session_id === activeSessionId)?.title;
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

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (activeSessionId && activeSessionId !== "offline") {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, activeSessionId);
    } else {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [activeSessionId]);

  // Keep the newest message in view. Scrolls only the thread pane, never the page.
  useEffect(() => {
    const pane = scrollRef.current;
    if (pane) pane.scrollTo({ top: pane.scrollHeight });
  }, [entries.length, pendingQuestion, outcomes.length, pending.length]);

  function resetChat() {
    setSessionId(undefined);
    setOutcomes([]);
    setPendingQuestion(null);
    setMobileHistoryOpen(false);
    if (typeof window !== "undefined") {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }

  function selectSession(id: string) {
    setSessionId(id);
    setOutcomes([]);
    setPendingQuestion(null);
    setMobileHistoryOpen(false);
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

  function submitMessage(raw: string, languageOverride?: Locale) {
    const message = raw.trim();
    const targetLanguage = languageOverride ?? locale;
    if (!message || !token || turnMutation.isPending) return;
    setPendingQuestion(message);
    setDraft("");
    turnMutation.mutate(
      { message, language: targetLanguage, session_id: activeSessionId },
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
          sessionCache.update(reply.session_id, (previous) => ({
            session_id: reply.session_id,
            language: targetLanguage,
            summary: previous?.summary ?? "",
            messages: [...(previous?.messages ?? []), newUserMsg, newAssistantMsg],
            pending: reply.pending ?? [],
          }));
          setSessionId(reply.session_id);
          setPendingQuestion(null);
          void sessionCache.refresh(reply.session_id);
        },
        onError: () => {
          setPendingQuestion(null);
          setDraft(message);
        },
      },
    );
  }

  function settlePending(booking: PendingBooking, outcome?: PlanOutcome) {
    if (activeSessionId) {
      sessionCache.update(activeSessionId, (previous) =>
        previous
          ? { ...previous, pending: previous.pending.filter((item) => item.id !== booking.id) }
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

  function handleToggleHistory() {
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setMobileHistoryOpen((open) => !open);
      return;
    }
    setDesktopHistoryOpen((open) => {
      window.localStorage.setItem(SIDEBAR_STORAGE_KEY, open ? "closed" : "open");
      return !open;
    });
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

  function stopReadAloud() {
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    setReadingAloud(false);
  }

  function toggleReadAloud() {
    if (typeof window === "undefined" || !latestReply) return;
    if (readingAloud) {
      stopReadAloud();
      return;
    }
    const synth = "speechSynthesis" in window ? window.speechSynthesis : null;
    const voices = synth ? synth.getVoices() : [];
    const hasNativeVoice =
      Boolean(synth) &&
      (voices.some((voice) => voice.lang.toLowerCase().startsWith(locale)) ||
        (locale === "en" && voices.length > 0));
    if (synth && hasNativeVoice) {
      synth.cancel();
      const utterance = new SpeechSynthesisUtterance(latestReply);
      utterance.lang = LOCALE_META[locale].speechLang;
      utterance.onend = () => setReadingAloud(false);
      utterance.onerror = () => setReadingAloud(false);
      setReadingAloud(true);
      synth.speak(utterance);
      return;
    }
    setSpeechNote(null);
    setReadingAloud(true);
    speakVoice.mutate(
      { text: latestReply, language: locale },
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

  const historyContent = (
    <ChatHistoryPanel
      sessions={sessionList}
      isLoading={sessions.isPending}
      activeSessionId={activeSessionId}
      isDeleting={deleteSession.isPending}
      onSelectSession={selectSession}
      onDeleteSession={handleDeleteSession}
      onNewChat={resetChat}
    />
  );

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
      <div className="flex min-h-0 w-full flex-1 overflow-hidden">
        {desktopHistoryOpen && (
          <aside
            aria-label={t("assistant.historyTitle")}
            className="hidden w-72 shrink-0 flex-col border-r border-border/60 bg-muted/20 lg:flex"
          >
            {historyContent}
          </aside>
        )}

        <Sheet open={mobileHistoryOpen} onOpenChange={setMobileHistoryOpen}>
          <SheetContent side="left" className="w-[min(20rem,85vw)] p-0">
            <SheetHeader className="sr-only">
              <SheetTitle>{t("assistant.historyTitle")}</SheetTitle>
            </SheetHeader>
            <div className="flex h-full min-h-0 flex-col pt-10">{historyContent}</div>
          </SheetContent>
        </Sheet>

        <main id="main-content" tabIndex={-1} className="flex min-h-0 min-w-0 flex-1 flex-col">
          <SessionToolbar
            activeTitle={activeTitle}
            hasConversation={entries.length > 0 || Boolean(activeSessionId)}
            sidebarOpen={desktopHistoryOpen}
            onToggleHistory={handleToggleHistory}
            onResetChat={resetChat}
          />

          <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
            <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col gap-4 px-4 py-6 sm:px-6">
              <MessageList
                entries={entries}
                pendingUserMessage={pendingQuestion}
                isThinking={turnMutation.isPending}
                readingAloud={readingAloud}
                onSelectStarter={(language, prompt) => {
                  setLocale(language);
                  submitMessage(prompt, language);
                }}
                onToggleReadAloud={toggleReadAloud}
              />

              <PendingPlanCard
                pending={pending}
                outcomes={outcomes}
                planError={planError}
                planBusy={planBusy}
                confirmingBookingId={
                  confirmPending.isPending ? confirmPending.variables?.bookingId : undefined
                }
                onConfirm={confirmBooking}
                onCancel={cancelBooking}
              />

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
          </div>

          <div className="shrink-0 border-t border-border/60 bg-background">
            <div className="mx-auto w-full max-w-3xl px-4 py-3 sm:px-6">
              <AssistantComposer
                draft={draft}
                hasToken={Boolean(token)}
                isRecording={isRecording}
                elapsedSeconds={elapsedSeconds}
                isTranscribing={transcribeVoice.isPending}
                isSending={turnMutation.isPending}
                onDraftChange={setDraft}
                onSubmit={handleSubmit}
                onKeyDown={handleKeyDown}
                onToggleListening={() => void toggleListening()}
              />
            </div>
          </div>
        </main>
      </div>
    </CitizenLayout>
  );
}
