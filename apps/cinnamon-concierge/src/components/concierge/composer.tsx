import type { FormEvent, KeyboardEvent } from "react";
import { ArrowUpIcon, Loader2Icon, ShieldCheckIcon } from "lucide-react";
import { cn } from "cn";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";

export function Composer({
  value,
  onChange,
  onSubmit,
  onKeyDown,
  isPending,
  signedIn,
  onSignIn,
  variant = "dock",
}: {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
  onKeyDown: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  isPending: boolean;
  signedIn: boolean;
  onSignIn: () => void;
  variant?: "hero" | "dock";
}) {
  const canSend = Boolean(value.trim()) && !isPending;

  return (
    <div className="flex flex-col gap-2">
      <form
        onSubmit={onSubmit}
        className={cn(
          "hotel-card flex items-end gap-2 rounded-[2rem] p-2 pl-5 ring-1 ring-transparent transition-[box-shadow] focus-within:ring-brand/60",
          variant === "hero" && "p-3 pl-7",
        )}
      >
        <Textarea
          id="concierge-input"
          name="message"
          aria-label="Message the concierge"
          rows={1}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={onKeyDown}
          placeholder={
            variant === "hero" ? "Plan a trip, check a park, find a train…" : "Ask a follow-up…"
          }
          className={cn(
            "max-h-40 min-h-10 border-0 bg-transparent px-0 py-2.5 leading-6 placeholder:text-muted-foreground hover:bg-transparent focus-visible:border-transparent focus-visible:bg-transparent focus-visible:ring-0 md:text-[15px]",
            variant === "hero" && "min-h-11 text-base md:text-[17px]",
          )}
        />
        {signedIn ? (
          <Button
            type="submit"
            size="icon"
            aria-label="Send"
            disabled={isPending || !value.trim()}
            className={cn(
              "shrink-0 transition-colors",
              variant === "hero" ? "size-11" : "size-10",
              !canSend && !isPending && "bg-secondary text-muted-foreground shadow-none",
            )}
          >
            {isPending ? (
              <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
            ) : (
              <ArrowUpIcon className="size-[18px]" aria-hidden="true" />
            )}
          </Button>
        ) : (
          <Button
            type="button"
            onClick={onSignIn}
            aria-label="Sign in to send"
            className={cn(
              "shrink-0 max-sm:px-0",
              variant === "hero" ? "h-11 px-5 max-sm:w-11" : "h-10 max-sm:w-10",
            )}
          >
            <ShieldCheckIcon aria-hidden="true" />
            <span className="hidden sm:inline">Sign in to send</span>
          </Button>
        )}
      </form>
      <p className="px-4 text-center text-xs text-muted-foreground">
        <span className="hidden sm:inline">Enter to send · Shift + Enter for a new line · </span>
        Nothing is booked until you approve it on CeylonGate
      </p>
    </div>
  );
}
