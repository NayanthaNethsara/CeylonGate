import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { useVoiceRecorder, type RecordedAudio } from "@/hooks/use-voice-recorder";
import {
  ApiError,
  type CitizenSessionMessage,
  type CitizenSessionView,
  type PendingBooking,
} from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { LOCALE_META, type Locale } from "@/lib/i18n/types";
import {
  useAccessToken,
  useCancelPending,
  useCitizenSession,
  useCitizenSessions,
  useCitizenTurn,
  useConfirmPending,
  useDeleteCitizenSession,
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

export function AssistantPage() {
  const queryClient = useQueryClient();
  const { locale, setLocale, t, localizeApiError } = useI18n();
  const [speechNote, setSpeechNote] = useState<string | null>(null);
  const [readingAloud, setReadingAloud] = useState(false);
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [desktopHistoryOpen, setDesktopHistoryOpen] = useState(true);
  const [mobileHistoryOpen, setMobileHistoryOpen] = useState(false);
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    return window.sessionStorage.getItem(SESSION_STORAGE_KEY) ?? undefined;
  });
  const [outcomes, setOutcomes] = useState<PlanOutcome[]>([]);
  const threadEndRef = useRef<HTMLDivElement | null>(null);

  const token = useAccessToken();
  const turnMutation = useCitizenTurn();
  const transcribeVoice = useTranscribeCitizenVoice();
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

  const sessionList = sessions.data ?? [];
  const activeTitle = sessionList.find((item) => item.session_id === activeSessionId)?.title;
  const latestReply = [...entries].reverse().find((item) => item.kind === "turn")?.reply ?? "";

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (activeSessionId && activeSessionId !== "offline") {
      window.sessionStorage.setItem(SESSION_STORAGE_KEY, activeSessionId);
    } else {
      window.sessionStorage.removeItem(SESSION_STORAGE_KEY);
    }
  }, [activeSessionId]);

  useEffect(() => {
    threadEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries.length, pendingQuestion, outcomes.length]);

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
          queryClient.setQueryData<CitizenSessionView>(
            ["citizen-session", reply.session_id],
            (previous) => ({
              session_id: reply.session_id,
              language: targetLanguage,
              summary: previous?.summary ?? "",
              messages: [...(previous?.messages ?? []), newUserMsg, newAssistantMsg],
              pending: reply.pending ?? [],
            }),
          );
          setSessionId(reply.session_id);
          setPendingQuestion(null);
          void queryClient.invalidateQueries({
            queryKey: ["citizen-session", reply.session_id],
          });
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

  function handleToggleHistory() {
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setMobileHistoryOpen((open) => !open);
      return;
    }
    setDesktopHistoryOpen((open) => !open);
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
      <div className="mx-auto flex min-h-0 w-full max-w-screen-2xl flex-1 overflow-hidden">
        {desktopHistoryOpen && (
          <aside
            aria-label={t("assistant.historyTitle")}
            className="hidden w-68 shrink-0 flex-col border-r border-border/50 bg-muted/20 lg:flex"
          >
            {historyContent}
          </aside>
        )}

        <Sheet open={mobileHistoryOpen} onOpenChange={setMobileHistoryOpen}>
          <SheetContent side="left" className="w-72 p-0">
            <SheetHeader className="sr-only">
              <SheetTitle>{t("assistant.historyTitle")}</SheetTitle>
            </SheetHeader>
            <div className="flex h-full flex-col pt-4">{historyContent}</div>
          </SheetContent>
        </Sheet>

        <main
          id="main-content"
          tabIndex={-1}
          className="mx-auto flex min-h-0 w-full max-w-4xl flex-1 flex-col gap-3 px-4 py-4 sm:px-6"
        >
          <SessionToolbar
            activeTitle={activeTitle}
            hasConversation={entries.length > 0 || Boolean(activeSessionId)}
            onToggleHistory={handleToggleHistory}
            onResetChat={resetChat}
          />

          <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto pr-1">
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

            <div ref={threadEndRef} />
          </div>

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
        </main>
      </div>
    </CitizenLayout>
  );
}
