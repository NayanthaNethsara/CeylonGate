import { BellIcon, BellRingIcon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTitle, PopoverTrigger } from "@/components/ui/popover";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import {
  useAcknowledgeCitizenAlert,
  useCitizenAlerts,
  useCitizenNotifications,
} from "@/lib/queries";

function departmentKey(department: string): TranslationKey {
  const normalized = department.trim().toLowerCase();
  if (normalized === "railways") return "alerts.department.railways";
  if (normalized === "wildlife") return "alerts.department.wildlife";
  return "alerts.department.portal";
}

function severityKey(severity: string): TranslationKey {
  const normalized = severity.trim().toLowerCase();
  if (normalized === "urgent") return "alerts.severity.urgent";
  if (normalized === "warning") return "alerts.severity.warning";
  return "alerts.severity.info";
}

const SEVERITY_DOT: Record<string, string> = {
  urgent: "bg-destructive",
  warning: "bg-amber-500",
  info: "bg-muted-foreground/50",
};

/** Bell button with a compact notifications panel anchored under it. */
export function CitizenNotificationsButton() {
  const { t, formatDateTime, localizeApiError } = useI18n();
  const alerts = useCitizenAlerts();
  const notifications = useCitizenNotifications();
  const acknowledge = useAcknowledgeCitizenAlert();

  const unread = (alerts.data ?? []).filter((item) => !item.acknowledged);
  // An SMS repeats an email's update, so the panel lists each update once, by its email.
  const updates = (notifications.data ?? []).filter((item) => item.channel === "email").slice(0, 8);
  const totalCount = unread.length;
  const hasUrgent = unread.some((item) => item.severity === "urgent");
  const isEmpty = unread.length === 0 && updates.length === 0;

  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("alerts.openNotifications")}
            className="relative px-2.5"
          />
        }
      >
        {totalCount > 0 ? (
          <BellRingIcon className="size-4" aria-hidden="true" />
        ) : (
          <BellIcon className="size-4" aria-hidden="true" />
        )}
        {totalCount > 0 && (
          <span
            className={`absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center px-1 text-[10px] leading-none font-semibold text-white tabular-nums ${
              hasUrgent ? "bg-destructive" : "bg-primary"
            }`}
          >
            {totalCount}
          </span>
        )}
      </PopoverTrigger>

      <PopoverContent className="flex max-h-[min(75vh,560px)] w-[min(400px,calc(100vw-1rem))] flex-col">
        <div className="flex items-baseline justify-between gap-3 border-b border-border/60 px-4 py-3">
          <PopoverTitle>{t("alerts.notificationsTitle")}</PopoverTitle>
          {totalCount > 0 && (
            <span className="text-xs text-muted-foreground">
              {t("alerts.unreadCount", { count: totalCount })}
            </span>
          )}
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain">
          {acknowledge.error && (
            <Alert variant="destructive" role="alert" className="m-3 w-auto">
              <AlertDescription>{localizeApiError(acknowledge.error)}</AlertDescription>
            </Alert>
          )}

          {isEmpty && (
            <p className="px-4 py-10 text-center text-sm text-muted-foreground">
              {t("alerts.noActiveAlerts")}
            </p>
          )}

          {unread.length > 0 && (
            <section aria-label={t("alerts.activeAlerts")}>
              <ul className="divide-y divide-border/60">
                {unread.map((alert) => {
                  const isAckingThis =
                    acknowledge.isPending && acknowledge.variables?.alertId === alert.alert_id;
                  return (
                    <li key={alert.alert_id} className="flex gap-3 px-4 py-3">
                      <span
                        aria-hidden="true"
                        className={`mt-1.5 size-2 shrink-0 ${
                          SEVERITY_DOT[alert.severity] ?? SEVERITY_DOT.info
                        }`}
                      />
                      <div className="flex min-w-0 flex-1 flex-col gap-1">
                        <p className="text-sm font-medium text-foreground">
                          <span className="sr-only">{t(severityKey(alert.severity))}: </span>
                          {alert.title}
                        </p>
                        <p className="text-[13px] leading-relaxed text-muted-foreground">
                          {alert.message}
                        </p>
                        <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 pt-0.5">
                          <span className="text-[11px] text-muted-foreground">
                            {t(departmentKey(alert.department))}
                            {alert.ref && ` · ${t("alerts.ref", { ref: alert.ref })}`}
                            {` · ${formatDateTime(alert.created_at)}`}
                          </span>
                          <button
                            type="button"
                            disabled={acknowledge.isPending}
                            onClick={() => acknowledge.mutate({ alertId: alert.alert_id })}
                            className="text-xs font-medium text-primary underline-offset-4 hover:underline disabled:opacity-50"
                          >
                            {isAckingThis ? t("alerts.acknowledging") : t("alerts.acknowledge")}
                          </button>
                        </div>
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          )}

          {updates.length > 0 && (
            <section aria-labelledby="notif-updates-heading">
              <h3
                id="notif-updates-heading"
                className="border-y border-border/60 bg-muted/40 px-4 py-1.5 text-[11px] font-medium text-muted-foreground"
              >
                {t("alerts.recentUpdates")}
              </h3>
              <ul className="divide-y divide-border/60">
                {updates.map((item) => (
                  <li key={item.id} className="flex flex-col gap-1 px-4 py-3">
                    <div className="flex items-baseline justify-between gap-3">
                      <p className="text-sm text-foreground">{item.subject}</p>
                      <span className="shrink-0 text-[11px] text-muted-foreground">
                        {formatDateTime(item.created_at)}
                      </span>
                    </div>
                    <p className="line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                      {item.body}
                    </p>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      </PopoverContent>
    </Popover>
  );
}

export function CitizenAlertsBanner() {
  const { t, formatDateTime, localizeApiError } = useI18n();
  const alerts = useCitizenAlerts();
  const acknowledge = useAcknowledgeCitizenAlert();

  const urgentUnread = (alerts.data ?? []).filter(
    (item) => !item.acknowledged && item.severity === "urgent",
  );
  if (urgentUnread.length === 0 && !acknowledge.error) return null;

  return (
    <section
      aria-live="polite"
      className="mx-auto flex w-full max-w-screen-2xl shrink-0 flex-col gap-2 px-4 pt-3 sm:px-6 lg:px-8"
    >
      {acknowledge.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(acknowledge.error)}</AlertDescription>
        </Alert>
      )}
      {urgentUnread.map((alert) => {
        const isAckingThis =
          acknowledge.isPending && acknowledge.variables?.alertId === alert.alert_id;
        return (
          <Alert
            key={alert.alert_id}
            variant="destructive"
            className="flex flex-wrap items-center justify-between gap-3 bg-card"
          >
            <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
              <BellRingIcon className="size-3.5 shrink-0 text-destructive" aria-hidden="true" />
              <Badge variant="outline">{t(departmentKey(alert.department))}</Badge>
              <span className="text-sm font-medium text-foreground">{alert.title}:</span>
              <span className="text-sm text-muted-foreground">{alert.message}</span>
              <span className="text-xs text-muted-foreground">
                · {formatDateTime(alert.created_at)}
              </span>
            </div>
            <Button
              type="button"
              size="sm"
              variant="outline"
              disabled={acknowledge.isPending}
              onClick={() => acknowledge.mutate({ alertId: alert.alert_id })}
              className="shrink-0"
            >
              {isAckingThis ? t("alerts.acknowledging") : t("alerts.acknowledge")}
            </Button>
          </Alert>
        );
      })}
    </section>
  );
}
