import { PanelLeftIcon, PlusIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";

type SessionToolbarProps = {
  activeTitle?: string;
  hasConversation: boolean;
  onToggleHistory: () => void;
  onResetChat: () => void;
};

export function SessionToolbar({
  activeTitle,
  hasConversation,
  onToggleHistory,
  onResetChat,
}: SessionToolbarProps) {
  const { t } = useI18n();

  return (
    <div className="flex shrink-0 items-center justify-between gap-2 border-b border-border/50 pb-2.5">
      <div className="flex min-w-0 items-center gap-2">
        <Button
          type="button"
          size="icon-sm"
          variant="ghost"
          aria-label={t("assistant.toggleHistory")}
          onClick={onToggleHistory}
        >
          <PanelLeftIcon className="size-4" aria-hidden="true" />
        </Button>
        <span className="truncate text-sm font-medium text-foreground">
          {activeTitle || t("assistant.eyebrow")}
        </span>
      </div>
      {hasConversation && (
        <Button type="button" size="xs" variant="outline" onClick={onResetChat}>
          <PlusIcon className="size-3.5" aria-hidden="true" />
          {t("assistant.newChat")}
        </Button>
      )}
    </div>
  );
}
