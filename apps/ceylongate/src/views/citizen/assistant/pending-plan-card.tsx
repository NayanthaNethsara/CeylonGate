import { Eyebrow } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { PendingBooking } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";
import { bookingReference, type PlanOutcome } from "./types";

type PendingPlanCardProps = {
  pending: PendingBooking[];
  outcomes: PlanOutcome[];
  planError: unknown;
  planBusy: boolean;
  confirmingBookingId?: string;
  onConfirm: (booking: PendingBooking) => void;
  onCancel: (booking: PendingBooking) => void;
};

export function PendingPlanCard({
  pending,
  outcomes,
  planError,
  planBusy,
  confirmingBookingId,
  onConfirm,
  onCancel,
}: PendingPlanCardProps) {
  const { t, formatCurrency, localizeApiError } = useI18n();

  if (pending.length === 0 && outcomes.length === 0) {
    return null;
  }

  return (
    <Card className="bg-primary/[0.04]" aria-live="polite">
      <CardHeader>
        <Eyebrow className="text-primary">{t("assistant.planEyebrow")}</Eyebrow>
        <CardTitle className="text-lg">
          {pending.length > 0 ? t("assistant.planPendingTitle") : t("assistant.planDoneTitle")}
        </CardTitle>
        <CardDescription>{t("assistant.planDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {Boolean(planError) && (
          <Alert variant="destructive" role="alert">
            <AlertDescription>{localizeApiError(planError)}</AlertDescription>
          </Alert>
        )}
        {pending.map((booking) => (
          <div key={booking.id} className="flex flex-col gap-3 border bg-card p-3.5">
            <p className="text-[15px] font-medium text-foreground">{booking.summary}</p>
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="lg"
                className="min-w-36"
                disabled={planBusy}
                onClick={() => onConfirm(booking)}
              >
                {confirmingBookingId === booking.id
                  ? t("assistant.bookingBusy")
                  : t("assistant.confirmBooking")}
              </Button>
              <Button
                type="button"
                size="lg"
                variant="outline"
                disabled={planBusy}
                onClick={() => onCancel(booking)}
              >
                {t("common.cancel")}
              </Button>
            </div>
          </div>
        ))}
        {outcomes.map((outcome) => (
          <Alert key={outcome.id} role="status">
            <AlertTitle className={cn("font-mono", outcome.kind === "booked" && "text-primary")}>
              {outcome.kind === "booked"
                ? bookingReference(outcome.result, formatCurrency)
                : t("assistant.noLongerWaiting")}
            </AlertTitle>
            <AlertDescription>
              {outcome.kind === "booked"
                ? outcome.summary
                : `${outcome.summary} · ${outcome.message}`}
            </AlertDescription>
          </Alert>
        ))}
      </CardContent>
    </Card>
  );
}
