import { useState } from "react";
import { BellIcon, BellRingIcon } from "lucide-react";
import { Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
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

export function CitizenNotificationsButton() {
  const { t, formatDateTime, localizeApiError } = useI18n();
  const [open, setOpen] = useState(false);
  const alerts = useCitizenAlerts();
  const notifications = useCitizenNotifications();
  const acknowledge = useAcknowledgeCitizenAlert();

  const unread = (alerts.data ?? []).filter((item) => !item.acknowledged);
  const updates = notifications.data ?? [];
  const totalCount = unread.length;
  const hasUrgent = unread.some((item) => item.severity === "urgent");

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-label={t("alerts.openNotifications")}
            className="relative gap-1.5 px-2.5"
          />
        }
      >
        <BellIcon className="size-4" aria-hidden="true" />
        {totalCount > 0 && (
          <Badge
            variant={hasUrgent ? "destructive" : "default"}
            className="h-4 min-w-4 px-1 text-[10px] leading-none tabular-nums"
          >
            {totalCount}
          </Badge>
        )}
      </SheetTrigger>
      <SheetContent side="right" className="overflow-y-auto sm:max-w-md">
        <SheetHeader>
          <SheetTitle className="flex items-center gap-2">
            <span>{t("alerts.notificationsTitle")}</span>
            {totalCount > 0 && (
              <Badge variant="secondary" className="text-[11px]">
                {t("alerts.unreadCount", { count: totalCount })}
              </Badge>
            )}
          </SheetTitle>
          <SheetDescription>{t("alerts.notificationsDescription")}</SheetDescription>
        </SheetHeader>

        <div className="flex flex-col gap-5 px-4 pb-6">
          <section className="flex flex-col gap-2.5">
            <h3 className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
              {t("alerts.activeAlerts")}
            </h3>
            {acknowledge.error && (
              <Alert variant="destructive" role="alert">
                <AlertDescription>{localizeApiError(acknowledge.error)}</AlertDescription>
              </Alert>
            )}
            {unread.length > 0 ? (
              unread.map((alert) => {
                const isUrgent = alert.severity === "urgent";
                const isAckingThis =
                  acknowledge.isPending && acknowledge.variables?.alertId === alert.alert_id;
                return (
                  <Alert
                    key={alert.alert_id}
                    variant={isUrgent ? "destructive" : "default"}
                    className="bg-card"
                  >
                    <div className="flex flex-col gap-2">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant={isUrgent ? "destructive" : "secondary"}>
                          {t(severityKey(alert.severity))}
                        </Badge>
                        <Badge variant="outline">{t(departmentKey(alert.department))}</Badge>
                        {alert.ref && (
                          <span className="font-mono text-[11px] text-muted-foreground">
                            {t("alerts.ref", { ref: alert.ref })}
                          </span>
                        )}
                      </div>
                      <AlertTitle className="text-foreground">{alert.title}</AlertTitle>
                      <AlertDescription className="text-muted-foreground">
                        {alert.message}
                      </AlertDescription>
                      <div className="flex items-center justify-between gap-2 pt-1">
                        <span className="text-[11px] text-muted-foreground">
                          {formatDateTime(alert.created_at)}
                        </span>
                        <Button
                          type="button"
                          size="xs"
                          variant="outline"
                          disabled={acknowledge.isPending}
                          onClick={() => acknowledge.mutate({ alertId: alert.alert_id })}
                        >
                          {isAckingThis ? t("alerts.acknowledging") : t("alerts.acknowledge")}
                        </Button>
                      </div>
                    </div>
                  </Alert>
                );
              })
            ) : (
              <Note>{t("alerts.noActiveAlerts")}</Note>
            )}
          </section>

          <section className="flex flex-col gap-2.5 border-t border-border/50 pt-4">
            <h3 className="text-xs font-semibold tracking-wider text-muted-foreground uppercase">
              {t("alerts.recentUpdates")}
            </h3>
            {updates.length > 0 ? (
              <div className="flex flex-col gap-2">
                {updates.slice(0, 8).map((item) => (
                  <div key={item.id} className="border border-border/60 bg-muted/25 p-3">
                    <div className="flex items-start justify-between gap-2">
                      <p className="text-sm font-medium text-foreground">{item.subject}</p>
                      <span className="shrink-0 text-[11px] text-muted-foreground">
                        {formatDateTime(item.created_at)}
                      </span>
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                      {item.body}
                    </p>
                  </div>
                ))}
              </div>
            ) : (
              <Note>{t("alerts.noRecentUpdates")}</Note>
            )}
          </section>
        </div>
      </SheetContent>
    </Sheet>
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
