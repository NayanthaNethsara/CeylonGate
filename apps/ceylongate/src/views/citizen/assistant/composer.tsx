import type { FormEvent, KeyboardEvent } from "react";
import { ArrowUpIcon, Loader2Icon, MicIcon, SquareIcon } from "lucide-react";
import { Note } from "@/components/typography";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupButton,
  InputGroupInput,
} from "@/components/ui/input-group";
import { useI18n } from "@/lib/i18n/context";

type AssistantComposerProps = {
  draft: string;
  hasToken: boolean;
  isRecording: boolean;
  elapsedSeconds: number;
  isTranscribing: boolean;
  isSending: boolean;
  onDraftChange: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
  onKeyDown: (event: KeyboardEvent<HTMLInputElement>) => void;
  onToggleListening: () => void;
};

export function AssistantComposer({
  draft,
  hasToken,
  isRecording,
  elapsedSeconds,
  isTranscribing,
  isSending,
  onDraftChange,
  onSubmit,
  onKeyDown,
  onToggleListening,
}: AssistantComposerProps) {
  const { t } = useI18n();

  return (
    <form onSubmit={onSubmit} className="flex shrink-0 flex-col gap-1.5 pt-2">
      <div className="flex items-center gap-2.5 border bg-card p-2 shadow-xs">
        <Button
          type="button"
          size="icon-lg"
          variant={isRecording ? "destructive" : "secondary"}
          aria-label={isRecording ? t("assistant.stopListening") : t("assistant.tapToSpeak")}
          aria-pressed={isRecording}
          disabled={!hasToken || isTranscribing}
          onClick={onToggleListening}
          className="size-11 shrink-0"
        >
          {isTranscribing ? (
            <Loader2Icon className="size-5 animate-spin" aria-hidden="true" />
          ) : isRecording ? (
            <SquareIcon className="size-4 fill-current" aria-hidden="true" />
          ) : (
            <MicIcon className="size-5" aria-hidden="true" />
          )}
        </Button>
        <div className="min-w-0 flex-1">
          <label htmlFor="ask" className="sr-only">
            {isRecording
              ? t("assistant.recording", { seconds: elapsedSeconds })
              : t("assistant.speakOrType")}
          </label>
          <InputGroup className="h-11 border-0 bg-transparent shadow-none ring-0 hover:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:bg-transparent has-[[data-slot=input-group-control]:focus-visible]:ring-0">
            <InputGroupInput
              id="ask"
              name="message"
              value={draft}
              onChange={(event) => onDraftChange(event.target.value)}
              onKeyDown={onKeyDown}
              placeholder={
                isRecording
                  ? t("assistant.recording", { seconds: elapsedSeconds })
                  : t("assistant.inputPlaceholder")
              }
              className="text-sm"
            />
            <InputGroupAddon align="inline-end">
              <InputGroupButton
                type="submit"
                variant="default"
                size="sm"
                disabled={!hasToken || isSending || isTranscribing || !draft.trim()}
                className="h-8 px-3"
              >
                {isSending ? (
                  <Loader2Icon className="animate-spin" aria-hidden="true" />
                ) : (
                  <ArrowUpIcon aria-hidden="true" />
                )}
                {t("assistant.send")}
              </InputGroupButton>
            </InputGroupAddon>
          </InputGroup>
        </div>
      </div>
      {isRecording && (
        <Note className="px-2 text-destructive">
          {t("assistant.recording", { seconds: elapsedSeconds })}
        </Note>
      )}
      {transcribeMessage(isTranscribing, t)}
    </form>
  );
}

function transcribeMessage(isTranscribing: boolean, t: (key: "assistant.transcribing") => string) {
  if (!isTranscribing) return null;
  return <Note className="px-2">{t("assistant.transcribing")}</Note>;
}
