"use client";

import { ChangeEvent, FormEvent, useState } from "react";
import { sendCitizenAssist } from "@/lib/api";

interface CitizenMessage {
  role: "user" | "assistant";
  text: string;
  attachmentName?: string;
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

export function CitizenPanel({ token }: CitizenPanelProps) {
  const [language, setLanguage] = useState("si-LK");
  const [message, setMessage] = useState("");
  const [sessionId, setSessionId] = useState<string | undefined>(undefined);
  const [messages, setMessages] = useState<CitizenMessage[]>([]);
  const [imageBase64, setImageBase64] = useState<string | undefined>(undefined);
  const [imageMimeType, setImageMimeType] = useState("image/jpeg");
  const [imageName, setImageName] = useState<string | null>(null);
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
      setError(null);
    };
    reader.readAsDataURL(file);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
        { role: "assistant", text: result.reply || "Request processed." },
      ]);
      setMessage("");
      setImageBase64(undefined);
      setImageName(null);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to get citizen assistance");
    } finally {
      setIsSending(false);
    }
  }

  return (
    <section className="rounded-lg border border-border bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-foreground">
            Free Citizen Voice & Document Assistant
          </h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Ask in Sinhala, Tamil, or English and upload document photos for pre-checks (LKR 0).
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label htmlFor="citizen-lang" className="text-xs font-medium text-muted-foreground">
            Voice Language
          </label>
          <select
            id="citizen-lang"
            value={language}
            onChange={(event) => setLanguage(event.target.value)}
            className="rounded border border-border bg-background px-2.5 py-1.5 text-sm text-foreground"
          >
            <option value="si-LK">Sinhala (si-LK)</option>
            <option value="ta-LK">Tamil (ta-LK)</option>
            <option value="en-US">English (en-US)</option>
          </select>
        </div>
      </div>

      <div className="mt-4 max-h-80 space-y-3 overflow-y-auto rounded-md border border-border bg-background p-4">
        {messages.length === 0 && (
          <p className="text-sm text-muted-foreground">
            Ask about train schedules, Yala park status, or upload a document photo to verify before
            visiting an office.
          </p>
        )}
        {messages.map((item, idx) => (
          <div
            key={`${item.role}-${idx}`}
            className={
              item.role === "user"
                ? "ml-auto max-w-xl rounded-md border border-border bg-surface p-3"
                : "mr-auto max-w-xl rounded-md border border-border bg-background p-3"
            }
          >
            <p className="font-mono text-xs uppercase text-muted-foreground">
              {item.role === "user" ? "Citizen" : "CeylonGate Assistant"}
            </p>
            <p className="mt-1 whitespace-pre-wrap text-sm text-foreground">{item.text}</p>
            {item.attachmentName && (
              <p className="mt-1 font-mono text-xs text-accent">
                Attachment: {item.attachmentName}
              </p>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="mt-4 space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleVoiceInput}
            disabled={isListening}
            className="rounded border border-border bg-background px-3 py-1.5 text-sm font-medium text-foreground disabled:opacity-50"
          >
            {isListening ? "Listening..." : "Speak (Mic)"}
          </button>

          <label className="cursor-pointer rounded border border-border bg-background px-3 py-1.5 text-sm font-medium text-foreground">
            Upload Document Photo
            <input type="file" accept="image/*" onChange={handleFileChange} className="sr-only" />
          </label>

          {imageName && (
            <span className="flex items-center gap-2 font-mono text-xs text-accent">
              <span>{imageName}</span>
              <button
                type="button"
                onClick={() => {
                  setImageBase64(undefined);
                  setImageName(null);
                }}
                className="underline"
              >
                Remove
              </button>
            </span>
          )}
        </div>

        <div className="flex gap-2">
          <input
            type="text"
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            placeholder="Ask a question in Sinhala, Tamil, or English..."
            className="flex-1 rounded-md border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <button
            type="submit"
            disabled={isSending}
            className="rounded-md bg-accent px-4 py-2 text-sm font-medium text-accent-foreground disabled:opacity-50"
          >
            {isSending ? "Sending..." : "Send"}
          </button>
        </div>
      </form>

      {error && (
        <p className="mt-3 rounded border border-destructive p-3 text-sm text-destructive">
          Error: {error}
        </p>
      )}
    </section>
  );
}
