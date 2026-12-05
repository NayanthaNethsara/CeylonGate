import { useState } from "react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { SupervisorTrain } from "@/lib/api";
import { useSetTrainStatus } from "@/lib/queries";
import { todayIso } from "@/views/staff/railways/shared";

/** Delays, cancels or restores a train over a date window. */
export function ServiceWindowForm({
  train,
  onDone,
}: {
  train: SupervisorTrain;
  onDone: () => void;
}) {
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
          Service window · {train.train_no} {train.name}
        </CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {setTrainStatus.error && (
          <Alert variant="destructive">
            <AlertDescription>{setTrainStatus.error.message}</AlertDescription>
          </Alert>
        )}
        <div className="grid gap-3 sm:grid-cols-4">
          <Field>
            <FieldLabel htmlFor="win-from">From</FieldLabel>
            <Input
              id="win-from"
              type="date"
              value={dateFrom}
              onChange={(event) => setDateFrom(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="win-to">To</FieldLabel>
            <Input
              id="win-to"
              type="date"
              value={dateTo}
              onChange={(event) => setDateTo(event.target.value)}
            />
          </Field>
          <Field>
            <FieldLabel htmlFor="win-delay">Delay (minutes)</FieldLabel>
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
            <FieldLabel htmlFor="win-reason">Public reason</FieldLabel>
            <Input
              id="win-reason"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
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
          Mark delayed
        </Button>
        <Button
          type="button"
          variant="destructive"
          disabled={setTrainStatus.isPending}
          onClick={() => apply("cancelled")}
        >
          Cancel window
        </Button>
        <Button
          type="button"
          variant="outline"
          disabled={setTrainStatus.isPending}
          onClick={() => apply("running")}
        >
          Restore running
        </Button>
        <Button type="button" variant="ghost" onClick={onDone}>
          Close
        </Button>
      </CardFooter>
    </Card>
  );
}
