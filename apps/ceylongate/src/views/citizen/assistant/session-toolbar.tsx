import { PanelLeftIcon, PlusIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";

type SessionToolbarProps = {
  activeTitle?: string;
  hasConversation: boolean;
  /** Desktop sidebar is open; it already has a "New chat" button. */
  sidebarOpen: boolean;
  onToggleHistory: () => void;
  onResetChat: () => void;
};

export function SessionToolbar({
  activeTitle,
  hasConversation,
  sidebarOpen,
  onToggleHistory,
  onResetChat,
}: SessionToolbarProps) {
  const { t } = useI18n();

  return (
    <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-border/60 px-2 sm:px-4">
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
        <Button
          type="button"
          size="xs"
          variant="outline"
          onClick={onResetChat}
          className={sidebarOpen ? "lg:hidden" : undefined}
        >
          <PlusIcon className="size-3.5" aria-hidden="true" />
          {t("assistant.newChat")}
        </Button>
      )}
    </div>
  );
}
