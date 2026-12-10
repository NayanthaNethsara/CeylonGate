import { Link } from "react-router";
import { Loader2Icon, SparklesIcon, Volume2Icon } from "lucide-react";
import { FormattedText } from "@/components/formatted-text";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import type { Locale } from "@/lib/i18n/types";
import { ReplySteps } from "./reply-steps";
import { STARTERS, type ChatEntry } from "./types";

type MessageListProps = {
  entries: ChatEntry[];
  pendingUserMessage: string | null;
  isThinking: boolean;
  readingAloud: boolean;
  onSelectStarter: (language: Locale, prompt: string) => void;
  onToggleReadAloud: () => void;
};

export function MessageList({
  entries,
  pendingUserMessage,
  isThinking,
  readingAloud,
  onSelectStarter,
  onToggleReadAloud,
}: MessageListProps) {
  const { t } = useI18n();

  if (entries.length === 0 && !pendingUserMessage) {
    return (
      <div className="my-auto flex w-full flex-col gap-5 py-4">
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <span className="flex size-8 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
              <SparklesIcon className="size-4" aria-hidden="true" />
            </span>
            <Eyebrow>{t("assistant.eyebrow")}</Eyebrow>
          </div>
          <h1 className="text-xl leading-snug font-semibold text-foreground sm:text-2xl">
            {t("assistant.heroTitle")}
          </h1>
          <p className="text-sm text-muted-foreground">{t("assistant.heroDescription")}</p>
        </div>

        <div className="flex flex-wrap gap-2">
          {STARTERS.map((starter) => (
            <Button
              key={starter.label}
              type="button"
              variant="outline"
              onClick={() => onSelectStarter(starter.language, starter.prompt)}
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
      </div>
    );
  }

  return (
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
                {index === entries.length - 1 && !isThinking && (
                  <Button
                    type="button"
                    variant="ghost"
                    size="xs"
                    onClick={onToggleReadAloud}
                    className="text-primary"
                  >
                    <Volume2Icon aria-hidden="true" />
                    {readingAloud ? t("assistant.stopReading") : t("assistant.readAloud")}
                  </Button>
                )}
              </div>
              <FormattedText text={entry.reply} />
              <ReplySteps steps={entry.steps} />
            </div>
          </div>
        ),
      )}

      {pendingUserMessage && (
        <div className="flex flex-col gap-3">
          <div className="ml-auto max-w-xl bg-primary px-4 py-3 text-primary-foreground">
            <p className="text-[10px] font-semibold tracking-wider uppercase opacity-75">
              {t("assistant.you")}
            </p>
            <p className="mt-1 text-sm leading-relaxed">{pendingUserMessage}</p>
          </div>
          {isThinking && (
            <div className="mr-auto w-full max-w-2xl border bg-card p-4">
              <Eyebrow className="text-primary">{t("assistant.assistant")}</Eyebrow>
              <div className="mt-2 flex items-center gap-2 text-sm text-muted-foreground">
                <Loader2Icon className="size-4 animate-spin text-primary" aria-hidden="true" />
                <span>{t("assistant.checkingServices")}</span>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
