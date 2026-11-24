"use client";

import { ChangeEvent, FormEvent, KeyboardEvent, useState } from "react";
import {
  ArrowUp,
  Image as ImageIcon,
  Loader2,
  Mic,
  MicOff,
  Paperclip,
  ShieldCheck,
  X,
} from "lucide-react";
import { FormattedText } from "@/components/FormattedText";
import { ProtocolTrace } from "@/components/ProtocolTrace";
import { AlertBanner, StatusBadge } from "@/components/ui";
import { type ProtocolTraceItem, sendCitizenAssist } from "@/lib/api";

interface CitizenMessage {
  role: "user" | "assistant";
  text: string;
  attachmentName?: string;
  toolTrace?: ProtocolTraceItem[];
}

interface CitizenPanelProps {
  token: string | null;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechRecognitionCtor = new () => SpeechRecognitionInstance;

const VOICE_LANGUAGES = [
  { code: "si-LK", label: "Sinhala" },
  { code: "ta-LK", label: "Tamil" },
  { code: "en-US", label: "English" },
] as const;

const STARTER_PROMPTS = [
  {
    langLabel: "Sinhala",
    langCode: "si-LK",
    prompt: "යාල ජාතික උද්‍යානයේ දැන් විවෘතව ඇති කොටස් මොනවාද?",
    description: "Check live Yala National Park block openings",
  },
  {
    langLabel: "Tamil",
    langCode: "ta-LK",
    prompt: "கண்டி முதல் எல்ல வரை செல்லும் ரயில் நேர அட்டவணை என்ன?",
    description: "Query Kandy to Ella railway schedules",
  },
  {
    langLabel: "English",
    langCode: "en-US",
    prompt: "Check if my attached Grama Niladhari letter is legible and complete before my visit.",
    description: "Pre-check an uploaded document photo before visiting",
  },
] as const;

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  if (typeof window === "undefined") {
    return null;
  }
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor;
    webkitSpeechRecognition?: SpeechRecognitionCtor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${Math.round(bytes / 1024)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function CitizenPanel({ token }: CitizenPanelProps) {
  const [language, setLanguage] = useState("si-LK");
  const [message, setMessage] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<CitizenMessage[]>([]);
  const [imageBase64, setImageBase64] = useState<string | undefined>(undefined);
  const [imageMimeType, setImageMimeType] = useState("image/jpeg");
  const [imageName, setImageName] = useState<string | null>(null);
  const [imageBytesSize, setImageBytesSize] = useState<number>(0);
  const [isListening, setIsListening] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function handleVoiceInput() {
    const Recognition = getSpeechRecognitionCtor();
    if (!Recognition) {
      setError("Browser speech recognition is unavailable here; type your message below.");
      return;
    }
    setError(null);
    const recognition = new Recognition();
    recognition.lang = language;
    recognition.interimResults = false;
    setIsListening(true);
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript ?? "";
      if (transcript) {
        setMessage((prev) => (prev ? `${prev} ${transcript}` : transcript));
      }
    };
    recognition.onerror = () => {
      setIsListening(false);
      setError("Voice capture failed; please type or retry.");
    };
    recognition.onend = () => {
      setIsListening(false);
    };
    recognition.start();
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file) {
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result ?? "");
      const commaIndex = dataUrl.indexOf(",");
      if (commaIndex === -1) {
        setError("Failed to read uploaded document image.");
        return;
      }
      setImageBase64(dataUrl.slice(commaIndex + 1));
      setImageMimeType(file.type || "image/jpeg");
      setImageName(file.name);
      setImageBytesSize(file.size);
      setError(null);
    };
    reader.readAsDataURL(file);
  }

  function clearAttachment() {
    setImageBase64(undefined);
    setImageName(null);
    setImageBytesSize(0);
  }

  async function submitMessage() {
    if (!token) {
      setError("Sign in with WSO2 (or paste a citizen token) before sending.");
      return;
    }
    const trimmed = message.trim();
    if (!trimmed) {
      return;
    }
    setError(null);
    setIsSending(true);
    setMessages((prev) => [
      ...prev,
      { role: "user", text: trimmed, attachmentName: imageName ?? undefined },
    ]);

    try {
      const result = await sendCitizenAssist(token, {
        message: trimmed,
        session_id: sessionId,
        image_base64: imageBase64,
        image_mime_type: imageMimeType,
      });
      setSessionId(result.session_id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: result.reply || "Request processed.",
          toolTrace: result.tool_trace,
        },
      ]);
      setMessage("");
      clearAttachment();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to get citizen assistance");
    } finally {
      setIsSending(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isSending && message.trim()) {
        void submitMessage();
      }
    }
  }

  return (
    <section className="mx-auto flex h-[calc(100vh-11rem)] min-h-[34rem] max-w-4xl flex-col overflow-hidden rounded-2xl border border-border bg-surface shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border px-6 py-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <h3 className="text-base font-semibold text-foreground">
            Citizen Voice & Document Assistant
          </h3>
          <StatusBadge tone="success" dot>
            Free Citizen Tier (LKR 0)
          </StatusBadge>
        </div>

        <div
          role="group"
          aria-label="Voice input language"
          className="inline-flex rounded-lg border border-border bg-background p-0.5"
        >
          {VOICE_LANGUAGES.map((lang) => (
            <button
              key={lang.code}
              type="button"
              onClick={() => setLanguage(lang.code)}
              aria-pressed={language === lang.code}
              className={
                language === lang.code
                  ? "rounded-md bg-accent px-2.5 py-1 text-xs font-medium text-accent-foreground"
                  : "rounded-md px-2.5 py-1 text-xs font-medium text-muted-foreground transition-colors hover:text-foreground"
              }
            >
              {lang.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex-1 space-y-5 overflow-y-auto px-6 py-6">
        {messages.length === 0 ? (
          <div className="flex h-full flex-col items-center justify-center py-4 text-center">
            <span className="inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-accent/25 bg-accent-soft text-accent shadow-xs">
              <ShieldCheck aria-hidden="true" className="h-6 w-6" />
            </span>
            <h4 className="mt-4 text-lg font-semibold tracking-tight text-foreground">
              How can CeylonGate assist you today?
            </h4>
            <p className="mt-1.5 max-w-md text-sm text-muted-foreground">
              Select a starter prompt below, speak using your microphone, or attach a document photo
              for instant pre-verification.
            </p>

            <div className="mt-6 grid w-full max-w-3xl gap-3 text-left sm:grid-cols-3">
              {STARTER_PROMPTS.map((starter) => (
                <button
                  key={starter.langCode}
                  type="button"
                  onClick={() => {
                    setLanguage(starter.langCode);
                    setMessage(starter.prompt);
                  }}
                  className="flex flex-col justify-between gap-2.5 rounded-xl border border-border bg-background p-4 text-left transition-colors hover:border-border-strong hover:bg-surface-elevated"
                >
                  <StatusBadge tone="accent">{starter.langLabel}</StatusBadge>
                  <p className="text-sm font-medium text-foreground">{starter.description}</p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((item, idx) =>
            item.role === "user" ? (
              <div
                key={`${item.role}-${idx}`}
                className="ml-auto max-w-xl rounded-2xl bg-accent px-4 py-3 text-accent-foreground shadow-xs"
              >
                <p className="font-mono text-[11px] uppercase tracking-wide opacity-80">Citizen</p>
                <p className="mt-1 whitespace-pre-wrap text-sm leading-relaxed">{item.text}</p>
                {item.attachmentName && (
                  <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-background/15 px-2.5 py-0.5 font-mono text-xs">
                    <Paperclip aria-hidden="true" className="h-3 w-3" />
                    {item.attachmentName}
                  </p>
                )}
              </div>
            ) : (
              <div key={`${item.role}-${idx}`} className="mr-auto flex max-w-2xl items-start gap-3">
                <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/20 bg-accent-soft text-accent">
                  <ShieldCheck aria-hidden="true" className="h-4 w-4" />
                </span>
                <div className="rounded-2xl border border-border bg-surface-elevated px-4 py-3 text-foreground">
                  <p className="mb-1.5 font-mono text-[11px] uppercase tracking-wide text-muted-foreground">
                    CeylonGate Assistant
                  </p>
                  <FormattedText text={item.text} />
                  <ProtocolTrace steps={item.toolTrace} />
                </div>
              </div>
            ),
          )
        )}

        {isSending && (
          <div className="mr-auto flex max-w-md items-center gap-3">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-accent/20 bg-accent-soft text-accent">
              <ShieldCheck aria-hidden="true" className="h-4 w-4" />
            </span>
            <div className="inline-flex items-center gap-2 rounded-2xl border border-border bg-surface-elevated px-4 py-2.5 text-sm text-muted-foreground">
              <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
              Checking public records...
            </div>
          </div>
        )}
      </div>

      <form
        onSubmit={handleSubmit}
        className="border-t border-border bg-surface-muted/40 px-6 py-4"
      >
        <div className="rounded-2xl border border-border bg-background p-3 shadow-xs transition-colors focus-within:border-accent">
          {imageName && (
            <div className="mb-2.5 flex items-center justify-between gap-3 rounded-xl border border-accent/20 bg-accent-soft px-3 py-2 text-xs text-accent">
              <div className="flex min-w-0 items-center gap-2.5">
                <ImageIcon aria-hidden="true" className="h-4 w-4 shrink-0" />
                <span className="truncate font-mono font-medium">{imageName}</span>
                {imageBytesSize > 0 && (
                  <span className="shrink-0 font-mono text-[11px] opacity-80">
                    {formatFileSize(imageBytesSize)}
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={clearAttachment}
                aria-label="Remove attachment"
                className="rounded-full p-1 transition-colors hover:bg-accent/15"
              >
                <X aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <textarea
            rows={1}
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question in Sinhala, Tamil, or English... (Enter to send)"
            className="max-h-36 w-full bg-transparent px-1 py-1 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
          />

          <div className="mt-2 flex items-center justify-between gap-2 border-t border-border pt-2">
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleVoiceInput}
                disabled={isListening}
                className={
                  isListening
                    ? "inline-flex items-center gap-1.5 rounded-lg border border-destructive/30 bg-destructive-soft px-3 py-1.5 text-xs font-medium text-destructive"
                    : "inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated"
                }
              >
                {isListening ? (
                  <MicOff aria-hidden="true" className="h-3.5 w-3.5" />
                ) : (
                  <Mic aria-hidden="true" className="h-3.5 w-3.5" />
                )}
                {isListening ? "Listening..." : "Speak"}
              </button>

              <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-elevated">
                <Paperclip aria-hidden="true" className="h-3.5 w-3.5" />
                Attach Photo
                <input
                  type="file"
                  accept="image/*"
                  onChange={handleFileChange}
                  className="sr-only"
                />
              </label>
            </div>

            <button
              type="submit"
              disabled={isSending || !message.trim()}
              aria-label="Send message"
              className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-accent text-accent-foreground shadow-xs transition-opacity hover:opacity-90 disabled:opacity-40"
            >
              {isSending ? (
                <Loader2 aria-hidden="true" className="h-4 w-4 animate-spin" />
              ) : (
                <ArrowUp aria-hidden="true" className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-3">
            <AlertBanner tone="destructive">Error: {error}</AlertBanner>
          </div>
        )}
      </form>
    </section>
  );
}
