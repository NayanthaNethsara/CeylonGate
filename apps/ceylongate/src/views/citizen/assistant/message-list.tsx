import { Link } from "react-router";
import { SparklesIcon, Volume2Icon } from "lucide-react";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import type { Locale } from "@/lib/i18n/types";
import { STARTERS, TRACE_LABELS, type ChatEntry } from "./types";

type MessageListProps = {
  entries: ChatEntry[];
  readingAloud: boolean;
  onSelectStarter: (language: Locale, prompt: string) => void;
  onToggleReadAloud: () => void;
};

export function MessageList({
  entries,
  readingAloud,
  onSelectStarter,
  onToggleReadAloud,
}: MessageListProps) {
  const { t } = useI18n();

  if (entries.length === 0) {
    return (
      <Card className="my-auto w-full">
        <CardHeader className="gap-2">
          <div className="flex items-center gap-2">
            <span className="flex size-8 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
              <SparklesIcon className="size-4" aria-hidden="true" />
            </span>
            <Eyebrow>{t("assistant.eyebrow")}</Eyebrow>
          </div>
          <CardTitle className="text-xl leading-snug sm:text-2xl">
            {t("assistant.heroTitle")}
          </CardTitle>
          <CardDescription>{t("assistant.heroDescription")}</CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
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
        </CardContent>
      </Card>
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
                {index === entries.length - 1 && (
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
              <p className="text-sm leading-relaxed whitespace-pre-line text-foreground">
                {entry.reply}
              </p>
              {entry.trace.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-1.5 border-t border-border/40 pt-2.5">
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
  );
}
