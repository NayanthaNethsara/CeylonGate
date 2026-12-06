import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import {
  ArrowUpIcon,
  Loader2Icon,
  MailIcon,
  MicIcon,
  RotateCcwIcon,
  SparklesIcon,
  Volume2Icon,
} from "lucide-react";
import { SANDBOX_NOTICE } from "@/components/portal-layout";
import { KeyValueList } from "@/components/section-card";
import { Eyebrow, Note } from "@/components/typography";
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
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group";
import {
  ApiError,
  type CitizenSessionMessage,
  type CitizenSessionView,
  type ConfirmedBooking,
  type PendingBooking,
  type ProtocolTraceItem,
} from "@/lib/api";
import { parkBlockRows } from "@/lib/park-status";
import {
  useAccessToken,
  useCancelPending,
  useCitizenNotifications,
  useCitizenParkStatus,
  useCitizenSession,
  useCitizenTurn,
  useConfirmPending,
} from "@/lib/queries";
import { cn } from "@/lib/utils";
import { CitizenLayout, type CitizenLanguage } from "@/views/citizen/citizen-layout";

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

function bookingReference(result: ConfirmedBooking): string {
  const permits = result.outcome?.permit_nos;
  const reference = result.pnr
    ? `PNR ${result.pnr}`
    : result.permit_no
      ? `Permit ${result.permit_no}`
      : permits && permits.length > 0
        ? `Permits ${permits.join(", ")}`
        : result.task_id
          ? `Warden review · ${result.state ?? "working"}`
          : "Booked";
  return result.fee_lkr === undefined ? reference : `${reference} · Fee LKR ${result.fee_lkr}`;
}

type SpeechRecognitionResultEvent = {
  results: ArrayLike<ArrayLike<{ transcript: string }>>;
};

type BrowserSpeechRecognition = {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: SpeechRecognitionResultEvent) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

const SPEECH_LANG: Record<CitizenLanguage, string> = {
  si: "si-LK",
  ta: "ta-IN",
  en: "en-US",
};

const STARTERS: { language: CitizenLanguage; label: string; prompt: string }[] = [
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

const INPUT_COPY: Record<
  CitizenLanguage,
  { idle: string; listening: string; placeholder: string; send: string }
> = {
  en: {
    idle: "Speak or type your request",
    listening: "Listening…",
    placeholder: "e.g. Check Kandy to Ella trains tomorrow or Yala block status",
    send: "Send",
  },
  si: {
    idle: "කතා කරන්න, නැත්නම් ලියන්න",
    listening: "අහගෙන ඉන්නවා…",
    placeholder: "උදා: හෙට මහනුවර සිට ඇල්ලට දුම්රිය ආසන බලන්න",
    send: "යවන්න",
  },
  ta: {
    idle: "பேசவும் அல்லது தட்டச்சு செய்யவும்",
    listening: "கேட்கிறேன்…",
    placeholder: "எ.கா: நாளை கண்டி முதல் எல்லா ரயில்களை பார்க்கவும்",
    send: "அனுப்பு",
  },
};

export function AssistantPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [languageOverride, setLanguageOverride] = useState<CitizenLanguage | null>(null);
  const [listening, setListening] = useState(false);
  const [speechNote, setSpeechNote] = useState<string | null>(null);
  const [readingAloud, setReadingAloud] = useState(false);
  const [draft, setDraft] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(() => {
    if (typeof window === "undefined") return undefined;
    return window.sessionStorage.getItem(SESSION_STORAGE_KEY) ?? undefined;
  });
  const [outcomes, setOutcomes] = useState<PlanOutcome[]>([]);

  const recognitionRef = useRef<BrowserSpeechRecognition | null>(null);
  const token = useAccessToken();
  const turnMutation = useCitizenTurn();
  const parkStatus = useCitizenParkStatus();
  const sessionQuery = useCitizenSession(sessionId);
  const notifications = useCitizenNotifications();
  const confirmPending = useConfirmPending();
  const cancelPending = useCancelPending();

  const isSessionNotFound =
    sessionQuery.error instanceof ApiError && sessionQuery.error.status === 404;
  const activeSessionId = isSessionNotFound ? undefined : sessionId;
  const activeSession = isSessionNotFound ? undefined : sessionQuery.data;
  const entries = activeSession ? messagesToEntries(activeSession.messages) : [];
  const pending = activeSession?.pending ?? [];
  const language: CitizenLanguage = languageOverride ?? activeSession?.language ?? "en";

  const closedBlocks = (parkStatus.data ?? []).filter((block) => block.status === "closed");
  const latestReply = [...entries].reverse().find((item) => item.kind === "turn")?.reply ?? "";
  const inputCopy = INPUT_COPY[language];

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

  function submitMessage(raw: string) {
    const message = raw.trim();
    if (!message || !token || turnMutation.isPending) return;
    turnMutation.mutate(
      { message, language, session_id: activeSessionId },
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
              language,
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
    return { id: booking.id, summary: booking.summary, kind: "gone", message: error.message };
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

  function toggleListening() {
    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }
    const win = window as unknown as {
      SpeechRecognition?: new () => BrowserSpeechRecognition;
      webkitSpeechRecognition?: new () => BrowserSpeechRecognition;
    };
    const SpeechRec = win.SpeechRecognition ?? win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setSpeechNote("Voice recognition is not supported in this browser. Type your request below.");
      return;
    }
    setSpeechNote(null);
    const recognition = new SpeechRec();
    recognition.lang = SPEECH_LANG[language];
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript ?? "";
      if (transcript) {
        setDraft((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    recognition.onerror = () => {
      setListening(false);
      setSpeechNote("Could not capture voice audio. Type your request below.");
    };
    recognition.onend = () => setListening(false);
    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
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
    utterance.lang = SPEECH_LANG[language];
    utterance.onend = () => setReadingAloud(false);
    utterance.onerror = () => setReadingAloud(false);
    setReadingAloud(true);
    window.speechSynthesis.speak(utterance);
  }

  return (
    <CitizenLayout
      viewportFit
      language={language}
      onLanguageChange={(next) => setLanguageOverride(next)}
      footer={
        <>
          <span lang="en">Free for citizens. Your voice is not stored.</span>
          <span lang="en">{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto grid min-h-0 w-full max-w-screen-2xl flex-1 gap-4 px-4 py-4 sm:px-6 lg:grid-cols-[minmax(0,1fr)_360px] lg:overflow-hidden lg:px-8"
      >
        <section aria-label="Conversation" className="flex min-h-0 min-w-0 flex-col gap-3">
          <div className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto pr-1">
            {entries.length > 0 && (
              <div className="flex max-w-3xl items-center justify-between">
                <Eyebrow>සංවාදය · Session</Eyebrow>
                <Button type="button" variant="ghost" size="sm" onClick={resetChat}>
                  <RotateCcwIcon aria-hidden="true" />
                  New chat
                </Button>
              </div>
            )}
            {entries.length === 0 ? (
              <Card className="max-w-3xl">
                <CardHeader className="gap-2">
                  <div className="flex items-center gap-2">
                    <span className="flex size-8 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                      <SparklesIcon className="size-4" aria-hidden="true" />
                    </span>
                    <Eyebrow>පුරවැසි සේවා · Citizen services</Eyebrow>
                  </div>
                  <CardTitle className="text-xl leading-snug sm:text-2xl">
                    Ask in Sinhala, Tamil or English to check trains, Yala blocks, or book seats
                  </CardTitle>
                  <CardDescription lang="en">
                    Uses your protected citizen quota at LKR 0 platform fee. Always confirms with
                    you before booking.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  {STARTERS.map((starter) => (
                    <Button
                      key={starter.label}
                      type="button"
                      variant="outline"
                      onClick={() => {
                        setLanguageOverride(starter.language);
                        setDraft(starter.prompt);
                      }}
                    >
                      {starter.label}
                    </Button>
                  ))}
                </CardContent>
              </Card>
            ) : (
              <div className="flex max-w-3xl flex-col gap-5">
                {entries.map((entry, index) =>
                  entry.kind === "system" ? (
                    <Alert key={index} lang="en" className="bg-primary/6">
                      <AlertTitle className="text-primary">Government update</AlertTitle>
                      <AlertDescription>{entry.content}</AlertDescription>
                    </Alert>
                  ) : (
                    <div key={index} className="flex flex-col gap-3">
                      {entry.question && (
                        <div className="ml-auto max-w-xl bg-primary px-4 py-3 text-primary-foreground">
                          <p className="text-[10px] font-semibold tracking-wider uppercase opacity-75">
                            ඔබ · You
                          </p>
                          <p className="mt-1 text-sm leading-relaxed">{entry.question}</p>
                        </div>
                      )}
                      <div className="mr-auto w-full max-w-2xl border bg-card p-4">
                        <div className="mb-2 flex items-center justify-between gap-2">
                          <Eyebrow className="text-primary">සහායක · Assistant</Eyebrow>
                          {index === entries.length - 1 && (
                            <Button
                              type="button"
                              variant="ghost"
                              size="xs"
                              lang="en"
                              onClick={toggleReadAloud}
                              className="text-primary"
                            >
                              <Volume2Icon aria-hidden="true" />
                              {readingAloud ? "Stop reading" : "Read aloud"}
                            </Button>
                          )}
                        </div>
                        <p className="text-sm leading-relaxed whitespace-pre-line text-foreground">
                          {entry.reply}
                        </p>
                        {entry.trace.length > 0 && (
                          <div
                            lang="en"
                            className="mt-3 flex flex-wrap gap-1.5 border-t border-border/40 pt-2.5"
                          >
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
              <Card lang="en" className="max-w-3xl bg-primary/[0.04]" aria-live="polite">
                <CardHeader>
                  <Eyebrow className="text-primary">සැලැස්ම · Plan</Eyebrow>
                  <CardTitle className="text-lg">
                    {pending.length > 0 ? "Check and confirm your booking" : "Your bookings"}
                  </CardTitle>
                  <CardDescription>
                    Nothing is booked until you press Confirm. You can cancel any item.
                  </CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  {planError && (
                    <Alert variant="destructive">
                      <AlertDescription>{planError.message}</AlertDescription>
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
                            ? "Booking…"
                            : "තහවුරු කරන්න · Confirm"}
                        </Button>
                        <Button
                          type="button"
                          size="lg"
                          variant="outline"
                          disabled={planBusy}
                          onClick={() => cancelBooking(booking)}
                        >
                          Cancel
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
                          ? bookingReference(outcome.result)
                          : "No longer waiting"}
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
              <Alert variant="destructive" lang="en" className="max-w-3xl">
                <AlertTitle>The assistant could not answer</AlertTitle>
                <AlertDescription>{turnMutation.error.message}</AlertDescription>
              </Alert>
            )}

            {speechNote && (
              <Alert lang="en" className="max-w-3xl">
                <AlertDescription>{speechNote}</AlertDescription>
              </Alert>
            )}
          </div>

          <form onSubmit={handleSubmit} className="flex max-w-3xl shrink-0 flex-col gap-1.5 pt-1">
            <div className="flex items-center gap-2.5 border bg-card p-2 shadow-xs">
              <Button
                type="button"
                size="icon-lg"
                variant={listening ? "destructive" : "secondary"}
                aria-label={listening ? "Stop listening" : "Tap and speak"}
                aria-pressed={listening}
                onClick={toggleListening}
                className="size-11 shrink-0"
              >
                <MicIcon className="size-5" aria-hidden="true" />
              </Button>
              <div className="min-w-0 flex-1">
                <label htmlFor="ask" className="sr-only">
                  {listening ? inputCopy.listening : inputCopy.idle}
                </label>
                <InputGroup className="h-11 border-0 bg-transparent shadow-none ring-0 hover:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:ring-0">
                  <InputGroupInput
                    id="ask"
                    name="message"
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                    onKeyDown={handleKeyDown}
                    placeholder={listening ? inputCopy.listening : inputCopy.placeholder}
                    className="text-sm"
                  />
                  <InputGroupAddon align="inline-end">
                    <InputGroupButton
                      type="submit"
                      variant="default"
                      size="sm"
                      disabled={!token || turnMutation.isPending || !draft.trim()}
                      className="h-8 px-3"
                    >
                      {turnMutation.isPending ? (
                        <Loader2Icon className="animate-spin" aria-hidden="true" />
                      ) : (
                        <ArrowUpIcon aria-hidden="true" />
                      )}
                      {inputCopy.send}
                    </InputGroupButton>
                  </InputGroupAddon>
                </InputGroup>
              </div>
            </div>
            {turnMutation.isPending && (
              <Note lang="en" className="px-2">
                Checking live services through the gateway…
              </Note>
            )}
          </form>
        </section>

        <Card
          size="sm"
          aria-label="Live service summary"
          className="self-start lg:max-h-full lg:overflow-y-auto"
        >
          <CardHeader>
            <CardDescription>සජීවී තත්ත්වය · Live truth</CardDescription>
            <CardTitle className="text-base">Yala &amp; Railways · Citizen channel</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {closedBlocks.length > 0 && (
              <Alert variant="destructive">
                <AlertTitle>වසා ඇති කලාප · Closed blocks</AlertTitle>
                <AlertDescription>
                  {closedBlocks
                    .map(
                      (block) =>
                        `${block.name} closed until ${block.closed_to ?? "notice"}${block.reason ? ` (${block.reason})` : ""}`,
                    )
                    .join(" · ")}
                </AlertDescription>
              </Alert>
            )}

            {parkStatus.data ? (
              <KeyValueList items={parkBlockRows(parkStatus.data)} />
            ) : (
              <Note lang="en">
                {parkStatus.isPending ? "Loading Yala status…" : "Park status unavailable."}
              </Note>
            )}

            <div className="flex items-baseline justify-between border border-border/60 bg-muted/45 px-3.5 py-3">
              <span className="text-sm font-medium text-foreground">සේවා ගාස්තුව · Platform fee</span>
              <span className="text-2xl font-bold tracking-tight text-primary tabular-nums">
                රු. 0
              </span>
            </div>
            <Note lang="en">
              Citizen bookings use the protected local quota and are logged at zero fee.
            </Note>

            {(notifications.data?.length ?? 0) > 0 && (
              <div lang="en" className="flex flex-col gap-2 border-t border-border/40 pt-4">
                <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
                  <MailIcon className="size-3.5" aria-hidden="true" />
                  <span>Recent email notifications</span>
                </div>
                <div className="flex flex-col gap-2">
                  {notifications.data?.slice(0, 3).map((item) => (
                    <div
                      key={item.id}
                      className="border border-border/60 bg-muted/40 p-2.5 text-xs"
                    >
                      <div className="font-medium text-foreground">{item.subject}</div>
                      <div className="line-clamp-2 text-muted-foreground">{item.body}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
          <CardFooter className="flex-col gap-2">
            <Button
              type="button"
              size="lg"
              className="w-full"
              onClick={() => navigate("/citizen/bookings")}
            >
              මගේ වෙන්කිරීම් බලන්න · View my bookings
            </Button>
          </CardFooter>
        </Card>
      </main>
    </CitizenLayout>
  );
}
