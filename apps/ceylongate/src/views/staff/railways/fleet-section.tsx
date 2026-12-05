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
import { useGenerateRuns, useRetireTrain } from "@/lib/queries";
import { ServiceWindowForm } from "@/views/staff/railways/service-window-form";
import { addDaysIso, formatFares, todayIso } from "@/views/staff/railways/shared";
import { TrainForm } from "@/views/staff/railways/train-form";

type Panel = { kind: "add" } | { kind: "edit" | "status"; train: SupervisorTrain } | null;

/** The fleet: routes, timetables and fares, with forms to add, edit and disrupt trains. */
export function FleetSection({
  trains,
  onSelectTrain,
}: {
  trains: SupervisorTrain[];
  onSelectTrain: (trainNo: string) => void;
}) {
  const retireTrain = useRetireTrain();
  const generateRuns = useGenerateRuns();
  const [panel, setPanel] = useState<Panel>(null);
  const close = () => setPanel(null);

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Note>
          Manage Sri Lanka Railways routes, intermediate stops, fares (LKR), run schedules, and
          service advisories.
        </Note>
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            disabled={generateRuns.isPending}
            onClick={() => generateRuns.mutate({ date_from: todayIso(), date_to: addDaysIso(30) })}
          >
            {generateRuns.isPending ? "Generating…" : "Extend schedule (+30d)"}
          </Button>
          <Button
            type="button"
            onClick={() => setPanel(panel?.kind === "add" ? null : { kind: "add" })}
          >
            {panel?.kind === "add" ? "Close form" : "Add new train"}
          </Button>
        </div>
      </div>

      {(retireTrain.error || generateRuns.error) && (
        <Alert variant="destructive">
          <AlertDescription>
            {retireTrain.error?.message ?? generateRuns.error?.message}
          </AlertDescription>
        </Alert>
      )}
      {generateRuns.data && (
        <Alert>
          <AlertDescription>
            Schedule checked: {generateRuns.data.created} new daily class runs generated.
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

      <SectionCard title="Active fleet" description={`${trains.length} trains configured`}>
        <Table className="min-w-190">
          <TableHeader>
            <TableRow>
              <TableHead>Train</TableHead>
              <TableHead>Route & stops</TableHead>
              <TableHead>Timetable</TableHead>
              <TableHead>Fares (LKR)</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Actions</TableHead>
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
                      ? `Cancelled (${train.cancelled_dates.length}d)`
                      : train.status === "delayed"
                        ? "Delayed"
                        : "Running"}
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
                      Load
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setPanel({ kind: "edit", train })}
                    >
                      Edit
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => setPanel({ kind: "status", train })}
                    >
                      Status
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      disabled={retireTrain.isPending}
                      onClick={() => retireTrain.mutate({ trainNo: train.train_no })}
                    >
                      Retire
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
