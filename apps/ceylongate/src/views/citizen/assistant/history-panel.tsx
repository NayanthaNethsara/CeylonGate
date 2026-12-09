import { MessageSquareIcon, PlusIcon, Trash2Icon } from "lucide-react";
import { Note } from "@/components/typography";
import { Button } from "@/components/ui/button";
import type { CitizenSessionSummary } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

type ChatHistoryPanelProps = {
  sessions: CitizenSessionSummary[];
  isLoading: boolean;
  activeSessionId?: string;
  isDeleting: boolean;
  onSelectSession: (sessionId: string) => void;
  onDeleteSession: (sessionId: string) => void;
  onNewChat: () => void;
};

export function ChatHistoryPanel({
  sessions,
  isLoading,
  activeSessionId,
  isDeleting,
  onSelectSession,
  onDeleteSession,
  onNewChat,
}: ChatHistoryPanelProps) {
  const { t, formatDateTime } = useI18n();

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-3 p-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
          {t("assistant.historyTitle")}
        </span>
      </div>

      <Button
        type="button"
        variant="outline"
        size="sm"
        onClick={onNewChat}
        className="w-full justify-start"
      >
        <PlusIcon className="size-3.5" aria-hidden="true" />
        {t("assistant.newChat")}
      </Button>

      <div className="flex min-h-0 flex-1 flex-col gap-1 overflow-y-auto pr-0.5">
        {isLoading ? (
          <Note className="px-1 py-2">{t("assistant.loadingHistory")}</Note>
        ) : sessions.length === 0 ? (
          <Note className="px-1 py-2">{t("assistant.noHistory")}</Note>
        ) : (
          sessions.map((item) => {
            const isActive = item.session_id === activeSessionId;
            return (
              <div
                key={item.session_id}
                className={cn(
                  "group flex items-start gap-1 border border-transparent transition-colors hover:bg-muted/70",
                  isActive && "border-primary/25 bg-primary/10",
                )}
              >
                <button
                  type="button"
                  onClick={() => onSelectSession(item.session_id)}
                  aria-current={isActive ? "true" : undefined}
                  className="flex min-w-0 flex-1 items-start gap-2 px-2.5 py-2 text-left"
                >
                  <MessageSquareIcon
                    className={cn(
                      "mt-0.5 size-3.5 shrink-0",
                      isActive ? "text-primary" : "text-muted-foreground",
                    )}
                    aria-hidden="true"
                  />
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-xs font-medium text-foreground">
                      {item.title}
                    </span>
                    <span className="block truncate text-[11px] text-muted-foreground">
                      {formatDateTime(item.last_seen_at)}
                    </span>
                  </span>
                </button>
                <Button
                  type="button"
                  size="icon-xs"
                  variant="ghost"
                  aria-label={t("assistant.deleteChat")}
                  disabled={isDeleting}
                  onClick={() => onDeleteSession(item.session_id)}
                  className="mt-1.5 mr-1 shrink-0 opacity-60 transition-opacity hover:opacity-100 lg:opacity-0 lg:group-hover:opacity-100 lg:focus-visible:opacity-100"
                >
                  <Trash2Icon className="size-3 text-muted-foreground" aria-hidden="true" />
                </Button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
