import { BellIcon, BellRingIcon } from "lucide-react";
import { Link } from "react-router";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from "@/components/ui/popover";
import { useI18n } from "@/lib/i18n/context";
import { useMarkStaffNotificationsRead, useStaffNotifications } from "@/lib/queries";

/** Work that came to this officer while they were away: new cases, answers to their questions,
 * refund requests, overdue work, and news on requests they helped with at a counter. */
export function StaffInboxButton({ enabled }: { enabled: boolean }) {
  const { t, formatDateTime } = useI18n();
  const inbox = useStaffNotifications(enabled);
  const markRead = useMarkStaffNotificationsRead();
  const items = inbox.data ?? [];
  const unread = items.filter((item) => item.unread).length;

  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("staff.inbox.open")}
            className="relative px-2.5"
          />
        }
      >
        {unread > 0 ? (
          <BellRingIcon className="size-4" aria-hidden="true" />
        ) : (
          <BellIcon className="size-4" aria-hidden="true" />
        )}
        {unread > 0 && (
          <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center bg-primary px-1 text-[10px] leading-none font-semibold text-white tabular-nums">
            {unread}
          </span>
        )}
      </PopoverTrigger>
      <PopoverContent className="flex max-h-[min(75vh,520px)] w-[min(380px,calc(100vw-1rem))] flex-col">
        <div className="flex items-baseline justify-between gap-3 border-b border-border/60 px-4 py-3">
          <PopoverTitle>{t("staff.inbox.title")}</PopoverTitle>
          {unread > 0 && (
            <button
              type="button"
              disabled={markRead.isPending}
              onClick={() => markRead.mutate()}
              className="text-xs font-medium text-primary underline-offset-4 hover:underline disabled:opacity-50"
            >
              {t("staff.inbox.markRead")}
            </button>
          )}
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          {items.length === 0 ? (
            <p className="px-4 py-10 text-center text-sm text-muted-foreground">
              {t("staff.inbox.empty")}
            </p>
          ) : (
            <ul className="divide-y divide-border/60">
              {items.map((item) => (
                <li key={item.id} className="flex gap-3 px-4 py-3">
                  <span
                    aria-hidden="true"
                    className={`mt-1.5 size-2 shrink-0 ${item.unread ? "bg-primary" : "bg-transparent"}`}
                  />
                  <div className="flex min-w-0 flex-1 flex-col gap-1">
                    <p className="text-sm font-medium text-foreground">{item.title}</p>
                    <p className="text-[13px] leading-relaxed text-muted-foreground">{item.body}</p>
                    <span className="text-[11px] text-muted-foreground">
                      {item.case_id && `${t("staff.inbox.case", { id: item.case_id })} · `}
                      {formatDateTime(item.created_at)}
                    </span>
                    {item.link && (
                      <Link
                        to={item.link}
                        className="self-start text-xs font-medium text-primary underline-offset-4 hover:underline"
                      >
                        {t("staff.inbox.openWork")}
                      </Link>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}
