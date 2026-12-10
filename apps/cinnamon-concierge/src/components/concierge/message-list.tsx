import { useEffect, useState, type Ref } from "react";
import { FormattedText } from "@/components/formatted-text";
import { ProtocolTrace } from "@/components/protocol-trace";
import { HorizonMark } from "@/components/app-sidebar";
import type { ChatMessage } from "@/lib/concierge-context";

const THINKING_STEPS = [
  "Thinking",
  "Checking live Yala park blocks",
  "Searching Sri Lanka Railways seats",
  "Holding rooms at Cinnamon",
  "Timing fleet pickups",
  "Preparing government consent",
];

function ConciergeAvatar() {
  return <HorizonMark className="size-7" />;
}

function Thinking() {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(
      () => setStep((current) => (current + 1) % THINKING_STEPS.length),
      2200,
    );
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
          {THINKING_STEPS[step]}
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

export function MessageList({
  messages,
  isPending,
  endRef,
}: {
  messages: ChatMessage[];
  isPending: boolean;
  endRef: Ref<HTMLDivElement>;
}) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 pt-6 pb-10 sm:px-6">
      {messages.map((message, index) =>
        message.role === "guest" ? (
          <div key={index} className="flex animate-rise justify-end">
            <div className="max-w-[85%] rounded-[22px] rounded-br-md bg-guest px-4.5 py-3 text-guest-foreground sm:max-w-xl">
              <p className="text-[15px] leading-relaxed whitespace-pre-wrap">{message.text}</p>
            </div>
          </div>
        ) : (
          <div key={index} className="flex animate-rise flex-col gap-2">
            <div className="flex items-center gap-2.5">
              <ConciergeAvatar />
              <span className="text-sm font-semibold text-foreground">Concierge</span>
            </div>
            <div className="min-w-0 sm:pl-[38px]">
              <FormattedText text={message.text} />
              <ProtocolTrace steps={message.toolTrace} />
            </div>
          </div>
        ),
      )}
      {isPending && <Thinking />}
      <div ref={endRef} />
    </div>
  );
}
