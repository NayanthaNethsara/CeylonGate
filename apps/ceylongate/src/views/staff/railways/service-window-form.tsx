import { useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { SupervisorTrain } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { useSetTrainStatus } from "@/lib/queries";
import { todayIso } from "@/views/staff/railways/shared";

export function ServiceWindowForm({
  train,
  onDone,
}: {
  train: SupervisorTrain;
  onDone: () => void;
}) {
  const { t, localizeApiError } = useI18n();
  const setTrainStatus = useSetTrainStatus();
  const [dateFrom, setDateFrom] = useState(todayIso);
  const [dateTo, setDateTo] = useState(todayIso);
  const [delayMinutes, setDelayMinutes] = useState("30");
  const [reason, setReason] = useState("Scheduled track maintenance");

  function apply(nextStatus: "cancelled" | "delayed" | "running") {
    setTrainStatus.mutate(
      {
        trainNo: train.train_no,
        status: nextStatus,
        date_from: dateFrom,
        date_to: dateTo,
        delay_minutes: nextStatus === "delayed" ? Math.max(1, Number(delayMinutes) || 30) : 0,
        reason: nextStatus === "running" ? undefined : reason.trim() || undefined,
      },
      { onSuccess: onDone },
    );
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">
          {t("staff.railways.serviceWindowTitle", {
            trainNo: train.train_no,
            name: train.name,
          })}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {setTrainStatus.error && (
          <Alert variant="destructive">
            <AlertDescription>{localizeApiError(setTrainStatus.error)}</AlertDescription>
          </Alert>
        )}
        <div className="grid gap-3 sm:grid-cols-4">
          <Field>
            <FieldLabel htmlFor="win-from">{t("staff.park.from")}</FieldLabel>
            <Input
              id="win-from"
              type="date"
              value={dateFrom}
              onChange={(event) => setDateFrom(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="win-to">{t("staff.park.to")}</FieldLabel>
            <Input
              id="win-to"
              type="date"
              value={dateTo}
              onChange={(event) => setDateTo(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="win-delay">{t("staff.railways.delayMinutes")}</FieldLabel>
            <Input
              id="win-delay"
              type="number"
              min={5}
              max={720}
              value={delayMinutes}
              onChange={(event) => setDelayMinutes(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="win-reason">{t("staff.park.publicReason")}</FieldLabel>
            <Input
              id="win-reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder={t("staff.railways.defaultDelayReason")}
            />
          </Field>
        </div>
      </CardContent>
      <CardFooter className="gap-2">
        <Button
          type="button"
          variant="outline"
          disabled={setTrainStatus.isPending}
          onClick={() => apply("delayed")}
        >
          {t("staff.railways.markDelayed")}
        </Button>
        <Button
          type="button"
          variant="destructive"
          disabled={setTrainStatus.isPending}
          onClick={() => apply("cancelled")}
        >
          {t("staff.railways.cancelWindow")}
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={setTrainStatus.isPending}
          onClick={() => apply("running")}
        >
          {t("staff.railways.restoreRunning")}
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          {t("staff.railways.close")}
        </Button>
      </CardFooter>
    </Card>
  );
}
