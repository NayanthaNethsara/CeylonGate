import { MessageSquareIcon, PlusIcon, Trash2Icon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useI18n } from "@/lib/i18n/context";

type SessionToolbarProps = {
  sessionItems: { value: string; label: string }[];
  activeSessionId?: string;
  hasEntries: boolean;
  isDeleting: boolean;
  onSelectSession: (sessionId: string) => void;
  onDeleteSession: (sessionId: string) => void;
  onResetChat: () => void;
};

export function SessionToolbar({
  sessionItems,
  activeSessionId,
  hasEntries,
  isDeleting,
  onSelectSession,
  onDeleteSession,
  onResetChat,
}: SessionToolbarProps) {
  const { t } = useI18n();

  if (sessionItems.length === 0 && !hasEntries) {
    return null;
  }

  return (
    <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-border/50 pb-2">
      <div className="flex min-w-0 items-center gap-2">
        {sessionItems.length > 0 && (
          <Select
            items={sessionItems}
            value={activeSessionId ?? null}
            onValueChange={(next) => {
              if (next) onSelectSession(next);
            }}
          >
            <SelectTrigger
              size="sm"
              aria-label={t("assistant.pastChats")}
              className="h-8 max-w-xs border-b-0 text-xs"
            >
              <MessageSquareIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
              <SelectValue placeholder={t("assistant.pastChats")} />
            </SelectTrigger>
            <SelectContent align="start">
              {sessionItems.map((item) => (
                <SelectItem key={item.value} value={item.value}>
                  {item.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
        {activeSessionId && (
          <Button
            type="button"
            size="icon-xs"
            variant="ghost"
            aria-label={t("assistant.deleteChat")}
            disabled={isDeleting}
            onClick={() => onDeleteSession(activeSessionId)}
          >
            <Trash2Icon className="size-3.5 text-muted-foreground" aria-hidden="true" />
          </Button>
        )}
      </div>
      {(hasEntries || activeSessionId) && (
        <Button type="button" size="xs" variant="outline" onClick={onResetChat}>
          <PlusIcon className="size-3.5" aria-hidden="true" />
          {t("assistant.newChat")}
        </Button>
      )}
    </div>
  );
}
