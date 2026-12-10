import { useState, type FormEvent } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { LoadPoint, Suggestion, TrainOption } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { useAddCarriage, useDecideSuggestion, useSetTrainStatus } from "@/lib/queries";
import { ChangeEffectNote } from "@/views/staff/change-effect-note";

function LoadChart({
  trainNo,
  trainName,
  travelClass,
  points,
  thresholdPct,
  loading,
}: {
  trainNo: string;
  trainName?: string;
  travelClass: string;
  points: LoadPoint[];
  thresholdPct: number;
  loading: boolean;
}) {
  const { t, formatDate, formatStatus } = useI18n();
  const classLabel = formatStatus(travelClass);
  const chartConfig = {
    load: { label: t("staff.railways.seatsTakenLabel"), color: "var(--chart-1)" },
  } satisfies ChartConfig;
  const chartData = points.map((point) => ({
    day: formatDate(point.date),
    load: Math.round(point.load_factor * 100),
    run_id: point.run_id,
  }));

  return (
    <SectionCard
      title={t("staff.railways.seatsTakenTitle")}
      description={t("staff.railways.seatsTakenDesc", {
        trainNo,
        trainName: trainName ? ` ${trainName}` : "",
        classLabel,
        threshold: thresholdPct,
      })}
    >
      {chartData.length > 0 ? (
        <ChartContainer config={chartConfig} className="aspect-auto h-60 w-full">
          <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16 }}>
            <CartesianGrid vertical={false} />
            <XAxis dataKey="day" tickLine={false} axisLine={false} />
            <YAxis domain={[0, 100]} tickLine={false} axisLine={false} unit="%" />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ReferenceLine y={thresholdPct} stroke="var(--destructive)" strokeDasharray="4 4" />
            <Bar dataKey="load" isAnimationActive={false}>
              {chartData.map((entry) => (
                <Cell
                  key={entry.run_id}
                  fill={entry.load >= thresholdPct ? "var(--destructive)" : "var(--color-load)"}
                />
              ))}
            </Bar>
          </BarChart>
        </ChartContainer>
      ) : (
        <Note>{loading ? t("staff.railways.loadingDemand") : t("staff.railways.noRuns")}</Note>
      )}
    </SectionCard>
  );
}

function RunControls({
  trainNo,
  points,
  thresholdPct,
  loading,
}: {
  trainNo: string;
  points: LoadPoint[];
  thresholdPct: number;
  loading: boolean;
}) {
  const { t, formatDate, localizeApiError } = useI18n();
  const addCarriage = useAddCarriage();
  const setTrainStatus = useSetTrainStatus();
  // A cancellation reaches everyone holding a seat, so it is confirmed with a public reason.
  const [cancelling, setCancelling] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  function confirmCancel(event: FormEvent) {
    event.preventDefault();
    if (!cancelling) return;
    setTrainStatus.mutate(
      {
        trainNo,
        status: "cancelled",
        date_from: cancelling,
        date_to: cancelling,
        reason: reason.trim(),
      },
      { onSuccess: () => setCancelling(null) },
    );
  }

  return (
    <SectionCard
      title={t("staff.railways.runControlsTitle")}
      description={t("staff.railways.runControlsDesc")}
    >
      {(addCarriage.error || setTrainStatus.error) && (
        <Alert variant="destructive" className="mb-3">
          <AlertDescription>
            {localizeApiError(addCarriage.error ?? setTrainStatus.error)}
          </AlertDescription>
        </Alert>
      )}
      {cancelling && (
        <form
          onSubmit={confirmCancel}
          className="mb-4 flex flex-col gap-3 border border-destructive/40 bg-destructive/5 p-4"
        >
          <p className="text-sm font-medium text-foreground">
            {t("staff.railways.cancelRunTitle", { train: trainNo, date: formatDate(cancelling) })}
          </p>
          <Field className="max-w-md">
            <FieldLabel htmlFor="run-cancel-reason">{t("staff.park.publicReason")}</FieldLabel>
            <Input
              id="run-cancel-reason"
              required
              autoFocus
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder={t("staff.railways.cancelReasonPlaceholder")}
            />
          </Field>
          <ChangeEffectNote target={trainNo} from={cancelling} to={cancelling} />
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              size="sm"
              variant="destructive"
              disabled={setTrainStatus.isPending || !reason.trim()}
            >
              {t("staff.railways.confirmCancelRun")}
            </Button>
            <Button type="button" size="sm" variant="outline" onClick={() => setCancelling(null)}>
              {t("staff.railways.keepRunning")}
            </Button>
          </div>
        </form>
      )}
      {points.length > 0 ? (
        <Table className="min-w-190">
          <TableHeader>
            <TableRow>
              <TableHead>{t("staff.railways.colDate")}</TableHead>
              <TableHead>{t("staff.railways.colRun")}</TableHead>
              <TableHead className="text-right">{t("staff.railways.colFare")}</TableHead>
              <TableHead className="text-right">{t("staff.railways.colCarriages")}</TableHead>
              <TableHead className="text-right">{t("staff.railways.colCapacity")}</TableHead>
              <TableHead className="text-right">{t("staff.railways.colLoad")}</TableHead>
              <TableHead className="text-right">{t("staff.railways.colPartnerCitizen")}</TableHead>
              <TableHead className="text-right">{t("staff.park.colActions")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {points.map((point) => {
              const loadPct = Math.round(point.load_factor * 100);
              const cancelled = point.status === "cancelled";
              const delayed = point.status === "delayed";
              return (
                <TableRow key={point.run_id}>
                  <TableCell className="text-foreground">{formatDate(point.date)}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs">{point.run_id}</span>
                      {cancelled && (
                        <Badge variant="destructive">{t("staff.status.cancelled")}</Badge>
                      )}
                      {delayed && (
                        <Badge variant="outline">
                          {t("staff.status.delayedMinutes", {
                            minutes: point.delay_minutes ?? 0,
                          })}
                        </Badge>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {point.fare_lkr.toLocaleString()}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">{point.carriages}</TableCell>
                  <TableCell className="text-right tabular-nums">{point.capacity}</TableCell>
                  <TableCell
                    className={
                      loadPct >= thresholdPct
                        ? "text-right font-semibold text-destructive tabular-nums"
                        : "text-right tabular-nums"
                    }
                  >
                    {loadPct}%
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {point.available_partner} / {point.available_citizen}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-1.5">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={cancelled || addCarriage.isPending}
                        onClick={() => addCarriage.mutate({ runId: point.run_id, seats: 60 })}
                      >
                        {t("staff.railways.add60Seats")}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant={cancelled || delayed ? "outline" : "ghost"}
                        disabled={setTrainStatus.isPending}
                        onClick={() => {
                          if (cancelled || delayed) {
                            setTrainStatus.mutate({
                              trainNo,
                              status: "running",
                              date_from: point.date,
                              date_to: point.date,
                            });
                            return;
                          }
                          setReason("");
                          setCancelling(point.date);
                        }}
                      >
                        {cancelled || delayed
                          ? t("staff.railways.restore")
                          : t("staff.park.cancel")}
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      ) : (
        <Note>
          {loading ? t("staff.railways.loadingSeats") : t("staff.railways.noRunsReturned")}
        </Note>
      )}
    </SectionCard>
  );
}

function Suggestions({ open }: { open: Suggestion[] }) {
  const { t, formatDate, formatStatus, localizeApiError } = useI18n();
  const decideSuggestion = useDecideSuggestion();
  const primary = open[0] ?? null;
  const others = open.slice(1);

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {primary
              ? t("staff.railways.suggestAddCarriage", {
                  travelClass: formatStatus(primary.evidence.class),
                  train: primary.evidence.train,
                  date: formatDate(primary.evidence.date),
                })
              : t("staff.railways.noOpenSuggestions")}
          </CardTitle>
          {primary && (
            <CardAction>
              <Badge>{t("staff.railways.needsApproval")}</Badge>
            </CardAction>
          )}
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {decideSuggestion.error && (
            <Alert variant="destructive">
              <AlertDescription>{localizeApiError(decideSuggestion.error)}</AlertDescription>
            </Alert>
          )}
          {primary ? (
            <>
              {primary.ai_text ? (
                <p className="text-sm leading-relaxed">{primary.ai_text}</p>
              ) : (
                <Note>{t("staff.railways.noAiExplanation")}</Note>
              )}
              <Note>
                {t("staff.railways.suggestionSeatsDetail", {
                  time: primary.evidence.depart_time.slice(0, 5),
                  total: primary.evidence.carriage_seats,
                  citizen: primary.evidence.seats_for_citizens,
                  partner: primary.evidence.seats_for_partners,
                })}
              </Note>
            </>
          ) : (
            <Note>{t("staff.railways.allWithinCapacity")}</Note>
          )}
        </CardContent>
        {primary && (
          <CardFooter className="gap-2">
            <Button
              type="button"
              size="lg"
              disabled={decideSuggestion.isPending}
              onClick={() => decideSuggestion.mutate({ id: primary.id, decision: "approve" })}
            >
              {t("staff.railways.approveCarriage")}
            </Button>
            <Button
              type="button"
              size="lg"
              variant="outline"
              disabled={decideSuggestion.isPending}
              onClick={() => decideSuggestion.mutate({ id: primary.id, decision: "decline" })}
            >
              {t("staff.railways.decline")}
            </Button>
          </CardFooter>
        )}
      </Card>

      <SectionCard title={t("staff.railways.otherSuggestions")}>
        {others.length > 0 ? (
          <ItemGroup className="gap-2">
            {others.map((item) => (
              <Item key={item.id} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {t("staff.railways.percentTaken", {
                      date: formatDate(item.evidence.date),
                      percent: Math.round(item.evidence.load_factor * 100),
                    })}
                  </ItemTitle>
                  <ItemDescription>{item.target}</ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={decideSuggestion.isPending}
                    onClick={() => decideSuggestion.mutate({ id: item.id, decision: "approve" })}
                  >
                    {t("staff.railways.approve")}
                  </Button>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>{t("staff.railways.suggestionsRecordedNote")}</Note>
        )}
      </SectionCard>
    </div>
  );
}

export function DemandSection({
  trains,
  trainNo,
  onTrainChange,
  travelClass,
  onClassChange,
  points,
  threshold,
  loading,
  openSuggestions,
}: {
  trains: TrainOption[];
  trainNo: string;
  onTrainChange: (trainNo: string) => void;
  travelClass: string;
  onClassChange: (travelClass: string) => void;
  points: LoadPoint[];
  threshold: number;
  loading: boolean;
  openSuggestions: Suggestion[];
}) {
  const { t, formatStatus } = useI18n();
  const thresholdPct = Math.round(threshold * 100);
  const classChoices = [
    { value: "first", label: formatStatus("first") },
    { value: "second", label: formatStatus("second") },
    { value: "observation", label: formatStatus("observation") },
  ];
  const trainChoices =
    trains.length > 0
      ? trains.map((item) => ({ value: item.train_no, label: `${item.train_no} ${item.name}` }))
      : [{ value: trainNo, label: `${trainNo} Podi Menike` }];

  return (
    <>
      <div className="flex flex-wrap gap-6">
        <ChoiceToggle
          label={t("staff.railways.train")}
          choices={trainChoices}
          value={trainNo}
          onChange={onTrainChange}
        />
        <ChoiceToggle
          label={t("staff.railways.class")}
          choices={classChoices}
          value={travelClass}
          onChange={onClassChange}
        />
      </div>
      <LoadChart
        trainNo={trainNo}
        trainName={trains.find((item) => item.train_no === trainNo)?.name}
        travelClass={travelClass}
        points={points}
        thresholdPct={thresholdPct}
        loading={loading}
      />
      <RunControls
        trainNo={trainNo}
        points={points}
        thresholdPct={thresholdPct}
        loading={loading}
      />
      <Suggestions open={openSuggestions} />
    </>
  );
}
