import { BellRingIcon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useAcknowledgeCitizenAlert, useCitizenAlerts } from "@/lib/queries";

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

export function CitizenAlertsBanner() {
  const { t, formatDateTime, localizeApiError } = useI18n();
  const alerts = useCitizenAlerts();
  const acknowledge = useAcknowledgeCitizenAlert();

  const unread = (alerts.data ?? []).filter((item) => !item.acknowledged);
  if (unread.length === 0 && !acknowledge.error) return null;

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
      {unread.map((alert) => {
        const isUrgent = alert.severity === "urgent";
        const isAckingThis =
          acknowledge.isPending && acknowledge.variables?.alertId === alert.alert_id;
        return (
          <Alert
            key={alert.alert_id}
            variant={isUrgent ? "destructive" : "default"}
            className="flex flex-wrap items-start justify-between gap-3 bg-card"
          >
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <div className="flex flex-wrap items-center gap-2">
                <BellRingIcon className="size-3.5 shrink-0 text-primary" aria-hidden="true" />
                <Badge variant={isUrgent ? "destructive" : "secondary"}>
                  {t(severityKey(alert.severity))}
                </Badge>
                <Badge variant="outline">{t(departmentKey(alert.department))}</Badge>
                {alert.ref && (
                  <span className="font-mono text-xs text-muted-foreground">
                    {t("alerts.ref", { ref: alert.ref })}
                  </span>
                )}
                <span className="font-mono text-[11px] text-muted-foreground">
                  {formatDateTime(alert.created_at)}
                </span>
              </div>
              <AlertTitle className="text-foreground">{alert.title}</AlertTitle>
              <AlertDescription className="text-muted-foreground">{alert.message}</AlertDescription>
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
