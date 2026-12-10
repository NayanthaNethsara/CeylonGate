import { useEffect, useState, type Ref } from "react";
import {
  BellRingIcon,
  CarFrontIcon,
  CircleCheckBigIcon,
  StampIcon,
  TriangleAlertIcon,
  type LucideIcon,
} from "lucide-react";
import { cn } from "cn";
import { FormattedText } from "@/components/formatted-text";
import { HorizonMark } from "@/components/app-sidebar";
import type { Stage, TripMessage } from "@/lib/api";

const THINKING: Record<Stage, string[]> = {
  gather: ["Reading your message", "Checking what I still need", "Thinking"],
  proposed: [
    "Reading your message",
    "Checking live train seats on CeylonGate",
    "Reading Yala park blocks",
    "Pricing Cinnamon hotels and drivers",
    "Laying out your days",
  ],
  awaiting_consent: ["Checking your approval on CeylonGate", "Getting ready to book"],
  booking: ["Looking at the booking job", "Thinking"],
  booked: ["Reading your trip", "Thinking"],
};

const UPDATE_SOURCES: { match: RegExp; icon: LucideIcon; tone: string }[] = [
  { match: /immigration/i, icon: StampIcon, tone: "text-svc-immigration" },
  { match: /fleet/i, icon: CarFrontIcon, tone: "text-svc-fleet" },
  { match: /concierge|ceylongate/i, icon: CircleCheckBigIcon, tone: "text-brand-ink" },
];

function ConciergeAvatar() {
  return <HorizonMark className="size-7" />;
}

function clock(at: number) {
  return new Date(at * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
}

function Thinking({ stage }: { stage: Stage }) {
  const steps = THINKING[stage];
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setStep((current) => current + 1), 1800);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="flex animate-rise flex-col gap-2" role="status" aria-live="polite">
      <div className="flex items-center gap-2.5">
        <ConciergeAvatar />
        <span className="text-sm font-semibold text-foreground">Concierge</span>
      </div>
      <div className="flex items-center gap-2.5 text-[15px] text-muted-foreground sm:pl-[38px]">
        <span key={step} className="animate-status">
          {steps[Math.min(step, steps.length - 1)]}
        </span>
        <span className="flex items-center gap-1" aria-hidden="true">
          {[0, 1, 2].map((dot) => (
            <span
              key={dot}
              className="size-1.5 animate-dot rounded-full bg-brand"
              style={{ animationDelay: `${dot * 0.15}s` }}
            />
          ))}
        </span>
      </div>
    </div>
  );
}

/** News an agent brought back on its own, maybe hours after the chat moved on. */
function UpdateCard({ message }: { message: TripMessage }) {
  const source = UPDATE_SOURCES.find((item) => item.match.test(message.source ?? ""));
  const warning = message.tone === "warning";
  const Icon = warning ? TriangleAlertIcon : (source?.icon ?? BellRingIcon);
  const iconTone = warning
    ? "text-warning"
    : message.tone === "success"
      ? "text-success"
      : (source?.tone ?? "text-brand-ink");
  return (
    <div className="flex animate-rise justify-center">
      <article
        aria-label={`Update from ${message.source ?? "the concierge"}`}
        className={cn(
          "hotel-card flex w-full max-w-2xl gap-3.5 rounded-2xl border-l-4 p-4",
          warning
            ? "border-warning"
            : message.tone === "success"
              ? "border-success"
              : "border-brand",
        )}
      >
        <span
          className={cn(
            "flex size-9 shrink-0 items-center justify-center rounded-full",
            warning
              ? "bg-warning/12"
              : message.tone === "success"
                ? "bg-success/12"
                : "bg-brand-soft",
          )}
        >
          <Icon className={cn("size-[18px]", iconTone)} aria-hidden="true" />
        </span>
        <div className="flex min-w-0 flex-col gap-1">
          <p className="text-xs font-medium tracking-wide text-muted-foreground uppercase">
            Update · {message.source ?? "Concierge"} · {clock(message.at)}
          </p>
          <p className="text-[15px] leading-relaxed text-foreground">{message.text}</p>
        </div>
      </article>
    </div>
  );
}

export function MessageList({
  messages,
  pendingMessage,
  isPending,
  stage,
  suggestions,
  onSuggestion,
  endRef,
}: {
  messages: TripMessage[];
  pendingMessage: string | null;
  isPending: boolean;
  stage: Stage;
  suggestions: string[];
  onSuggestion: (text: string) => void;
  endRef: Ref<HTMLDivElement>;
}) {
  const lastConcierge = messages.findLastIndex((message) => message.role === "concierge");
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-7 px-4 pt-6 pb-10 sm:px-6">
      {messages.map((message, index) => {
        if (message.kind === "update") {
          return <UpdateCard key={`${message.at}-${index}`} message={message} />;
        }
        if (message.role === "guest") {
          return (
            <div key={`${message.at}-${index}`} className="flex animate-rise justify-end">
              <div className="max-w-[85%] rounded-[22px] rounded-br-md bg-guest px-4.5 py-3 text-guest-foreground sm:max-w-xl">
                <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{message.text}</p>
              </div>
            </div>
          );
        }
        const showChips =
          index === lastConcierge && !isPending && !pendingMessage && suggestions.length > 0;
        return (
          <div key={`${message.at}-${index}`} className="flex animate-rise flex-col gap-2">
            <div className="flex items-center gap-2.5">
              <ConciergeAvatar />
              <span className="text-sm font-semibold text-foreground">Concierge</span>
              <span className="tabular text-xs text-muted-foreground">{clock(message.at)}</span>
            </div>
            <div className="flex min-w-0 flex-col gap-3 sm:pl-[38px]">
              <FormattedText text={message.text} />
              {showChips && (
                <div className="flex flex-wrap gap-2" role="group" aria-label="Quick answers">
                  {suggestions.map((suggestion, chip) => (
                    <button
                      key={suggestion}
                      type="button"
                      onClick={() => onSuggestion(suggestion)}
                      style={{ animationDelay: `${chip * 60}ms` }}
                      className={cn(
                        "animate-rise rounded-full border px-4 py-2 text-sm font-medium transition-colors",
                        chip === 0
                          ? "border-transparent bg-primary text-primary-foreground hover:bg-primary/90"
                          : "border-border bg-card text-foreground hover:border-brand/50 hover:bg-brand-soft",
                      )}
                    >
                      {suggestion}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        );
      })}
      {pendingMessage && (
        <div className="flex animate-rise justify-end">
          <div className="max-w-[85%] rounded-[22px] rounded-br-md bg-guest px-4.5 py-3 text-guest-foreground opacity-80 sm:max-w-xl">
            <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{pendingMessage}</p>
          </div>
        </div>
      )}
      {isPending && <Thinking stage={stage} />}
      <div ref={endRef} />
    </div>
  );
}
