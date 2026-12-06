import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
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
import { formatColomboDate } from "@/lib/format";
import { useAddCarriage, useDecideSuggestion, useSetTrainStatus } from "@/lib/queries";
import { CLASS_CHOICES } from "@/views/staff/railways/shared";

const chartConfig = {
  load: { label: "Seats taken (%)", color: "var(--chart-1)" },
} satisfies ChartConfig;

/** Seats taken per day for one train and class, against the suggestion threshold. */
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
  const classLabel = CLASS_CHOICES.find((item) => item.value === travelClass)?.label ?? travelClass;
  const chartData = points.map((point) => ({
    day: formatColomboDate(point.date),
    load: Math.round(point.load_factor * 100),
    run_id: point.run_id,
  }));
  return (
    <SectionCard
      title="Seats taken per day"
      description={`${trainNo}${trainName ? ` ${trainName}` : ""} · ${classLabel} · dashed line = ${thresholdPct}% suggestion threshold`}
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
        <Note>
          {loading ? "Loading 14-day demand…" : "No scheduled runs for this train and class."}
        </Note>
      )}
    </SectionCard>
  );
}

/** Each run's seats, with a carriage to add and the date to cancel or restore. */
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
  const addCarriage = useAddCarriage();
  const setTrainStatus = useSetTrainStatus();
  return (
    <SectionCard
      title="Live seat availability & run controls"
      description="Add a 60-seat carriage directly or cancel/restore individual departure dates"
    >
      {(addCarriage.error || setTrainStatus.error) && (
        <Alert variant="destructive" className="mb-3">
          <AlertDescription>
            {addCarriage.error?.message ?? setTrainStatus.error?.message}
          </AlertDescription>
        </Alert>
      )}
      {points.length > 0 ? (
        <Table className="min-w-190">
          <TableHeader>
            <TableRow>
              <TableHead>Date</TableHead>
              <TableHead>Run</TableHead>
              <TableHead className="text-right">Fare (LKR)</TableHead>
              <TableHead className="text-right">Carriages</TableHead>
              <TableHead className="text-right">Capacity</TableHead>
              <TableHead className="text-right">Load</TableHead>
              <TableHead className="text-right">Partner / Citizen</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {points.map((point) => {
              const loadPct = Math.round(point.load_factor * 100);
              const cancelled = point.status === "cancelled";
              const delayed = point.status === "delayed";
              return (
                <TableRow key={point.run_id}>
                  <TableCell className="text-foreground">{formatColomboDate(point.date)}</TableCell>
                  <TableCell className="flex items-center gap-2">
                    <span className="font-mono text-xs">{point.run_id}</span>
                    {cancelled && <Badge variant="destructive">Cancelled</Badge>}
                    {delayed && <Badge variant="outline">+{point.delay_minutes ?? 0}m delay</Badge>}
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
                        +60 seats
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant={cancelled || delayed ? "outline" : "ghost"}
                        disabled={setTrainStatus.isPending}
                        onClick={() =>
                          setTrainStatus.mutate({
                            trainNo,
                            status: cancelled || delayed ? "running" : "cancelled",
                            date_from: point.date,
                            date_to: point.date,
                            reason: cancelled || delayed ? undefined : "Operational adjustment",
                          })
                        }
                      >
                        {cancelled || delayed ? "Restore" : "Cancel"}
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      ) : (
        <Note>{loading ? "Loading live seats…" : "No runs returned."}</Note>
      )}
    </SectionCard>
  );
}

/** The first open carriage suggestion to decide, and the others below it. */
function Suggestions({ open }: { open: Suggestion[] }) {
  const decideSuggestion = useDecideSuggestion();
  const primary = open[0] ?? null;
  const others = open.slice(1);
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">
            {primary
              ? `Add one ${primary.evidence.class} class carriage to ${primary.evidence.train} (${primary.evidence.date})`
              : "No open carriage suggestions"}
          </CardTitle>
          {primary && (
            <CardAction>
              <Badge>Needs your approval</Badge>
            </CardAction>
          )}
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {decideSuggestion.error && (
            <Alert variant="destructive">
              <AlertDescription>{decideSuggestion.error.message}</AlertDescription>
            </Alert>
          )}
          {primary ? (
            <>
              {primary.ai_text ? (
                <p className="text-sm leading-relaxed">{primary.ai_text}</p>
              ) : (
                <Note>
                  AI explanation unavailable. The figures below decide the suggestion; the
                  explanation is added when the model is back.
                </Note>
              )}
              <Note>
                {primary.evidence.depart_time.slice(0, 5)} · {primary.evidence.carriage_seats} seats
                added ({primary.evidence.seats_for_citizens} for citizens,{" "}
                {primary.evidence.seats_for_partners} for partners)
              </Note>
            </>
          ) : (
            <Note>
              All runs are within capacity or suggestions have been decided. Use Scan demand to
              check again.
            </Note>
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
              Approve carriage
            </Button>
            <Button
              type="button"
              size="lg"
              variant="outline"
              disabled={decideSuggestion.isPending}
              onClick={() => decideSuggestion.mutate({ id: primary.id, decision: "decline" })}
            >
              Decline
            </Button>
          </CardFooter>
        )}
      </Card>

      <SectionCard title="Other suggestions">
        {others.length > 0 ? (
          <ItemGroup className="gap-2">
            {others.map((item) => (
              <Item key={item.id} variant="muted" size="sm">
                <ItemContent>
                  <ItemTitle>
                    {item.evidence.date} · {Math.round(item.evidence.load_factor * 100)}% taken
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
                    Approve
                  </Button>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            Suggestions are made from booking numbers. The decision and your name are recorded.
          </Note>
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
  const thresholdPct = Math.round(threshold * 100);
  const trainChoices =
    trains.length > 0
      ? trains.map((item) => ({ value: item.train_no, label: `${item.train_no} ${item.name}` }))
      : [{ value: trainNo, label: `${trainNo} Podi Menike` }];
  return (
    <>
      <div className="flex flex-wrap gap-6">
        <ChoiceToggle
          label="Train"
          choices={trainChoices}
          value={trainNo}
          onChange={onTrainChange}
        />
        <ChoiceToggle
          label="Class"
          choices={CLASS_CHOICES}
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
