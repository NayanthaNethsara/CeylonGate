import { useState } from "react";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { SupervisorTrain } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { useGenerateRuns, useRetireTrain } from "@/lib/queries";
import { ServiceWindowForm } from "@/views/staff/railways/service-window-form";
import { addDaysIso, formatFares, todayIso } from "@/views/staff/railways/shared";
import { TrainForm } from "@/views/staff/railways/train-form";

type Panel = { kind: "add" } | { kind: "edit" | "status"; train: SupervisorTrain } | null;

export function FleetSection({
  trains,
  onSelectTrain,
}: {
  trains: SupervisorTrain[];
  onSelectTrain: (trainNo: string) => void;
}) {
  const { t, localizeApiError } = useI18n();
  const retireTrain = useRetireTrain();
  const generateRuns = useGenerateRuns();
  const [panel, setPanel] = useState<Panel>(null);
  const close = () => setPanel(null);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Note>{t("staff.railways.fleetNote")}</Note>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={generateRuns.isPending}
            onClick={() => generateRuns.mutate({ date_from: todayIso(), date_to: addDaysIso(30) })}
          >
            {generateRuns.isPending
              ? t("staff.railways.generating")
              : t("staff.railways.extendSchedule")}
          </Button>
          <Button
            type="button"
            onClick={() => setPanel(panel?.kind === "add" ? null : { kind: "add" })}
          >
            {panel?.kind === "add"
              ? t("staff.railways.closeForm")
              : t("staff.railways.addNewTrain")}
          </Button>
        </div>
      </div>

      {(retireTrain.error || generateRuns.error) && (
        <Alert variant="destructive">
          <AlertDescription>
            {localizeApiError(retireTrain.error ?? generateRuns.error)}
          </AlertDescription>
        </Alert>
      )}
      {generateRuns.data && (
        <Alert>
          <AlertDescription>
            {t("staff.railways.runsGenerated", { count: generateRuns.data.created })}
          </AlertDescription>
        </Alert>
      )}

      {panel?.kind === "add" && <TrainForm onDone={close} />}
      {panel?.kind === "edit" && (
        <TrainForm key={panel.train.train_no} train={panel.train} onDone={close} />
      )}
      {panel?.kind === "status" && (
        <ServiceWindowForm key={panel.train.train_no} train={panel.train} onDone={close} />
      )}

      <SectionCard
        title={t("staff.railways.activeFleet")}
        description={t("staff.railways.trainsConfigured", { count: trains.length })}
      >
        <Table className="min-w-190">
          <TableHeader>
            <TableRow>
              <TableHead>{t("staff.railways.train")}</TableHead>
              <TableHead>{t("staff.railways.colRouteStops")}</TableHead>
              <TableHead>{t("staff.railways.colTimetable")}</TableHead>
              <TableHead>{t("staff.railways.colFares")}</TableHead>
              <TableHead>{t("staff.park.colStatus")}</TableHead>
              <TableHead className="text-right">{t("staff.park.colActions")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {trains.map((train) => (
              <TableRow key={train.train_no}>
                <TableCell className="font-medium text-foreground">
                  {train.train_no} · {train.name}
                </TableCell>
                <TableCell>
                  <div>
                    {train.origin} → {train.destination}
                  </div>
                  <div className="text-xs text-muted-foreground">{train.stops.join(" → ")}</div>
                </TableCell>
                <TableCell>
                  {train.depart_time} – {train.arrive_time}
                </TableCell>
                <TableCell className="text-xs">{formatFares(train.fares_lkr)}</TableCell>
                <TableCell>
                  <Badge variant={train.status === "cancelled" ? "destructive" : "outline"}>
                    {train.status === "cancelled"
                      ? t("staff.status.cancelledDays", { days: train.cancelled_dates.length })
                      : train.status === "delayed"
                        ? t("staff.status.delayed")
                        : t("staff.status.running")}
                  </Badge>
                </TableCell>
                <TableCell className="text-right">
                  <div className="flex justify-end gap-1.5">
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      onClick={() => onSelectTrain(train.train_no)}
                    >
                      {t("staff.railways.loadAction")}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setPanel({ kind: "edit", train })}
                    >
                      {t("staff.railways.editAction")}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setPanel({ kind: "status", train })}
                    >
                      {t("staff.railways.statusAction")}
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={retireTrain.isPending}
                      onClick={() => retireTrain.mutate({ trainNo: train.train_no })}
                    >
                      {t("staff.railways.retireAction")}
                    </Button>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </SectionCard>
    </div>
  );
}
