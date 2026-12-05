import { useState, type FormEvent } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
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
import { Checkbox } from "@/components/ui/checkbox";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { LoadPoint, SupervisorTrain } from "@/lib/api";
import { formatColomboDate, formatColomboDateTime } from "@/lib/format";
import {
  useAddCarriage,
  useCancelRailBooking,
  useCheckinRailBooking,
  useCreateCounterBooking,
  useCreateTrain,
  useDecideSuggestion,
  useGenerateRuns,
  useLoad,
  useRailwaysSummary,
  useRetireTrain,
  useScan,
  useSetTrainStatus,
  useSuggestions,
  useSupervisorBookings,
  useSupervisorTrains,
  useUpdateTrain,
} from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const chartConfig = {
  load: { label: "Seats taken (%)", color: "var(--chart-1)" },
} satisfies ChartConfig;

const CLASS_CHOICES = [
  { value: "first", label: "1st class" },
  { value: "second", label: "2nd class" },
  { value: "observation", label: "Observation" },
];

const todayIso = () => new Date().toISOString().slice(0, 10);
const addDaysIso = (days: number) => {
  const date = new Date();
  date.setDate(date.getDate() + days);
  return date.toISOString().slice(0, 10);
};

function parseStops(raw: string): string[] {
  return raw
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
}

function formatFares(fares: Record<string, number>): string {
  const order = [
    ["first", "1st"],
    ["second", "2nd"],
    ["observation", "Obs"],
  ];
  return order
    .filter(([key]) => fares[key] !== undefined)
    .map(([key, label]) => `${label}: ${fares[key].toLocaleString()}`)
    .join(" · ");
}

function FleetSection({
  trains,
  onSelectTrain,
}: {
  trains: SupervisorTrain[];
  onSelectTrain: (trainNo: string) => void;
}) {
  const createTrain = useCreateTrain();
  const updateTrain = useUpdateTrain();
  const retireTrain = useRetireTrain();
  const generateRuns = useGenerateRuns();
  const setTrainStatus = useSetTrainStatus();

  const [showAdd, setShowAdd] = useState(false);
  const [newNo, setNewNo] = useState("");
  const [newName, setNewName] = useState("");
  const [newOrigin, setNewOrigin] = useState("Kandy");
  const [newDest, setNewDest] = useState("Ella");
  const [newStops, setNewStops] = useState("Kandy, Peradeniya, Nanu Oya, Ella");
  const [newDepart, setNewDepart] = useState("09:15");
  const [newArrive, setNewArrive] = useState("15:30");
  const [newFirstFare, setNewFirstFare] = useState("3000");
  const [newSecondFare, setNewSecondFare] = useState("1500");
  const [newObsFare, setNewObsFare] = useState("4000");
  const [newClasses, setNewClasses] = useState<string[]>(["first", "second"]);

  const [editing, setEditing] = useState<SupervisorTrain | null>(null);
  const [editName, setEditName] = useState("");
  const [editOrigin, setEditOrigin] = useState("");
  const [editDest, setEditDest] = useState("");
  const [editStops, setEditStops] = useState("");
  const [editDepart, setEditDepart] = useState("");
  const [editArrive, setEditArrive] = useState("");
  const [editFirstFare, setEditFirstFare] = useState("");
  const [editSecondFare, setEditSecondFare] = useState("");
  const [editObsFare, setEditObsFare] = useState("");

  const [statusTarget, setStatusTarget] = useState<SupervisorTrain | null>(null);
  const [dateFrom, setDateFrom] = useState(todayIso);
  const [dateTo, setDateTo] = useState(todayIso);
  const [delayMinutes, setDelayMinutes] = useState("30");
  const [reason, setReason] = useState("Scheduled track maintenance");

  function submitCreate(event: FormEvent) {
    event.preventDefault();
    if (newClasses.length === 0) return;
    const fares: Record<string, number> = {};
    if (newClasses.includes("first") && Number(newFirstFare) > 0)
      fares.first = Number(newFirstFare);
    if (newClasses.includes("second") && Number(newSecondFare) > 0)
      fares.second = Number(newSecondFare);
    if (newClasses.includes("observation") && Number(newObsFare) > 0)
      fares.observation = Number(newObsFare);
    createTrain.mutate(
      {
        train_no: newNo.trim(),
        name: newName.trim(),
        origin: newOrigin.trim(),
        destination: newDest.trim(),
        stops: parseStops(newStops),
        depart_time: newDepart,
        arrive_time: newArrive,
        classes: newClasses,
        fares_lkr: fares,
      },
      {
        onSuccess: () => {
          setShowAdd(false);
          setNewNo("");
          setNewName("");
        },
      },
    );
  }

  function startEdit(train: SupervisorTrain) {
    setStatusTarget(null);
    setEditing(train);
    setEditName(train.name);
    setEditOrigin(train.origin);
    setEditDest(train.destination);
    setEditStops(train.stops.join(", "));
    setEditDepart(train.depart_time);
    setEditArrive(train.arrive_time);
    setEditFirstFare(String(train.fares_lkr.first ?? ""));
    setEditSecondFare(String(train.fares_lkr.second ?? ""));
    setEditObsFare(String(train.fares_lkr.observation ?? ""));
  }

  function submitEdit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    const fares: Record<string, number> = {};
    if (Number(editFirstFare) > 0) fares.first = Number(editFirstFare);
    if (Number(editSecondFare) > 0) fares.second = Number(editSecondFare);
    if (Number(editObsFare) > 0) fares.observation = Number(editObsFare);
    updateTrain.mutate(
      {
        trainNo: editing.train_no,
        name: editName.trim(),
        origin: editOrigin.trim(),
        destination: editDest.trim(),
        stops: parseStops(editStops),
        depart_time: editDepart,
        arrive_time: editArrive,
        fares_lkr: fares,
      },
      { onSuccess: () => setEditing(null) },
    );
  }

  function applyStatus(nextStatus: "cancelled" | "delayed" | "running") {
    if (!statusTarget) return;
    setTrainStatus.mutate(
      {
        trainNo: statusTarget.train_no,
        status: nextStatus,
        date_from: dateFrom,
        date_to: dateTo,
        delay_minutes: nextStatus === "delayed" ? Math.max(1, Number(delayMinutes) || 30) : 0,
        reason: nextStatus === "running" ? undefined : reason.trim() || undefined,
      },
      { onSuccess: () => setStatusTarget(null) },
    );
  }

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
          <Button type="button" onClick={() => setShowAdd((open) => !open)}>
            {showAdd ? "Close form" : "Add new train"}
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

      {showAdd && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Add train service</CardTitle>
          </CardHeader>
          <form onSubmit={submitCreate} className="contents">
            <CardContent>
              {createTrain.error && (
                <Alert variant="destructive" className="mb-4">
                  <AlertDescription>{createTrain.error.message}</AlertDescription>
                </Alert>
              )}
              <FieldGroup className="grid gap-4 sm:grid-cols-3">
                <Field>
                  <FieldLabel htmlFor="train-no">Train number (4 digits)</FieldLabel>
                  <Input
                    id="train-no"
                    required
                    pattern="\d{4}"
                    placeholder="1099"
                    value={newNo}
                    onChange={(event) => setNewNo(event.target.value)}
                  />
                </Field>
                <Field className="sm:col-span-2">
                  <FieldLabel htmlFor="train-name">Service name</FieldLabel>
                  <Input
                    id="train-name"
                    required
                    placeholder="Kandy Flyer"
                    value={newName}
                    onChange={(event) => setNewName(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="train-origin">Origin</FieldLabel>
                  <Input
                    id="train-origin"
                    required
                    value={newOrigin}
                    onChange={(event) => setNewOrigin(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="train-dest">Destination</FieldLabel>
                  <Input
                    id="train-dest"
                    required
                    value={newDest}
                    onChange={(event) => setNewDest(event.target.value)}
                  />
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field>
                    <FieldLabel htmlFor="train-depart">Departs</FieldLabel>
                    <Input
                      id="train-depart"
                      type="time"
                      required
                      value={newDepart}
                      onChange={(event) => setNewDepart(event.target.value)}
                    />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="train-arrive">Arrives</FieldLabel>
                    <Input
                      id="train-arrive"
                      type="time"
                      required
                      value={newArrive}
                      onChange={(event) => setNewArrive(event.target.value)}
                    />
                  </Field>
                </div>
                <Field className="sm:col-span-3">
                  <FieldLabel htmlFor="train-stops">Stops (comma separated)</FieldLabel>
                  <Input
                    id="train-stops"
                    value={newStops}
                    onChange={(event) => setNewStops(event.target.value)}
                  />
                </Field>
                <div className="sm:col-span-3">
                  <FieldLabel className="mb-2 block">Classes offered</FieldLabel>
                  <div className="flex flex-wrap gap-4">
                    {CLASS_CHOICES.map((choice) => (
                      <Field key={choice.value} orientation="horizontal">
                        <Checkbox
                          id={`new-class-${choice.value}`}
                          checked={newClasses.includes(choice.value)}
                          onCheckedChange={(checked) =>
                            setNewClasses((current) =>
                              checked
                                ? [...current, choice.value]
                                : current.filter((item) => item !== choice.value),
                            )
                          }
                        />
                        <FieldLabel htmlFor={`new-class-${choice.value}`} className="font-normal">
                          {choice.label}
                        </FieldLabel>
                      </Field>
                    ))}
                  </div>
                </div>
                <Field>
                  <FieldLabel htmlFor="new-fare-first">1st class fare (LKR)</FieldLabel>
                  <Input
                    id="new-fare-first"
                    type="number"
                    min={100}
                    value={newFirstFare}
                    onChange={(event) => setNewFirstFare(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="new-fare-second">2nd class fare (LKR)</FieldLabel>
                  <Input
                    id="new-fare-second"
                    type="number"
                    min={100}
                    value={newSecondFare}
                    onChange={(event) => setNewSecondFare(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="new-fare-obs">Observation fare (LKR)</FieldLabel>
                  <Input
                    id="new-fare-obs"
                    type="number"
                    min={100}
                    value={newObsFare}
                    onChange={(event) => setNewObsFare(event.target.value)}
                  />
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter className="gap-2">
              <Button type="submit" disabled={createTrain.isPending || newClasses.length === 0}>
                {createTrain.isPending ? "Creating…" : "Create train & seed 21 days"}
              </Button>
              <Button type="button" variant="outline" onClick={() => setShowAdd(false)}>
                Cancel
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      {editing && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Edit schedule & fares · {editing.train_no} {editing.name}
            </CardTitle>
          </CardHeader>
          <form onSubmit={submitEdit} className="contents">
            <CardContent>
              {updateTrain.error && (
                <Alert variant="destructive" className="mb-4">
                  <AlertDescription>{updateTrain.error.message}</AlertDescription>
                </Alert>
              )}
              <FieldGroup className="grid gap-4 sm:grid-cols-3">
                <Field>
                  <FieldLabel htmlFor="edit-name">Service name</FieldLabel>
                  <Input
                    id="edit-name"
                    required
                    value={editName}
                    onChange={(event) => setEditName(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-origin">Origin</FieldLabel>
                  <Input
                    id="edit-origin"
                    required
                    value={editOrigin}
                    onChange={(event) => setEditOrigin(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-dest">Destination</FieldLabel>
                  <Input
                    id="edit-dest"
                    required
                    value={editDest}
                    onChange={(event) => setEditDest(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-depart">Departs</FieldLabel>
                  <Input
                    id="edit-depart"
                    type="time"
                    required
                    value={editDepart}
                    onChange={(event) => setEditDepart(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-arrive">Arrives</FieldLabel>
                  <Input
                    id="edit-arrive"
                    type="time"
                    required
                    value={editArrive}
                    onChange={(event) => setEditArrive(event.target.value)}
                  />
                </Field>
                <Field className="sm:col-span-3">
                  <FieldLabel htmlFor="edit-stops">Stops (comma separated)</FieldLabel>
                  <Input
                    id="edit-stops"
                    value={editStops}
                    onChange={(event) => setEditStops(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-fare-first">1st class fare (LKR)</FieldLabel>
                  <Input
                    id="edit-fare-first"
                    type="number"
                    min={100}
                    value={editFirstFare}
                    onChange={(event) => setEditFirstFare(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-fare-second">2nd class fare (LKR)</FieldLabel>
                  <Input
                    id="edit-fare-second"
                    type="number"
                    min={100}
                    value={editSecondFare}
                    onChange={(event) => setEditSecondFare(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="edit-fare-obs">Observation fare (LKR)</FieldLabel>
                  <Input
                    id="edit-fare-obs"
                    type="number"
                    min={100}
                    value={editObsFare}
                    onChange={(event) => setEditObsFare(event.target.value)}
                  />
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter className="gap-2">
              <Button type="submit" disabled={updateTrain.isPending}>
                {updateTrain.isPending ? "Saving…" : "Save schedule"}
              </Button>
              <Button type="button" variant="outline" onClick={() => setEditing(null)}>
                Cancel
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      {statusTarget && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Service window · {statusTarget.train_no} {statusTarget.name}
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
              onClick={() => applyStatus("delayed")}
            >
              Mark delayed
            </Button>
            <Button
              type="button"
              variant="destructive"
              disabled={setTrainStatus.isPending}
              onClick={() => applyStatus("cancelled")}
            >
              Cancel window
            </Button>
            <Button
              type="button"
              variant="outline"
              disabled={setTrainStatus.isPending}
              onClick={() => applyStatus("running")}
            >
              Restore running
            </Button>
            <Button type="button" variant="ghost" onClick={() => setStatusTarget(null)}>
              Close
            </Button>
          </CardFooter>
        </Card>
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
                      onClick={() => startEdit(train)}
                    >
                      Edit
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      onClick={() => {
                        setEditing(null);
                        setStatusTarget(train);
                      }}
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

function BookingsSection({ trains, runs }: { trains: SupervisorTrain[]; runs: LoadPoint[] }) {
  const [trainFilter, setTrainFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [pnrQuery, setPnrQuery] = useState("");
  const [counterRunId, setCounterRunId] = useState("");
  const [counterSeats, setCounterSeats] = useState("1");
  const [counterRef, setCounterRef] = useState("COUNTER");

  const bookings = useSupervisorBookings({
    trainNo: trainFilter,
    status: statusFilter,
    pnr: pnrQuery,
  });
  const counterBook = useCreateCounterBooking();
  const checkinBooking = useCheckinRailBooking();
  const cancelBooking = useCancelRailBooking();

  const rows = bookings.data ?? [];
  const bookableRuns = runs.filter(
    (run) => run.status !== "cancelled" && run.available_citizen > 0,
  );
  const selectedRunId =
    counterRunId && bookableRuns.some((run) => run.run_id === counterRunId)
      ? counterRunId
      : (bookableRuns[0]?.run_id ?? "");
  const trainChoices = [
    { value: "all", label: "All trains" },
    ...trains.map((train) => ({ value: train.train_no, label: train.train_no })),
  ];

  function submitCounterBooking(event: FormEvent) {
    event.preventDefault();
    if (!selectedRunId) return;
    counterBook.mutate({
      run_id: selectedRunId,
      seats: Math.max(1, Number(counterSeats) || 1),
      passenger_ref: counterRef.trim() || "COUNTER",
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Station counter ticket issue</CardTitle>
        </CardHeader>
        <form onSubmit={submitCounterBooking} className="contents">
          <CardContent>
            {counterBook.error && (
              <Alert variant="destructive" className="mb-3">
                <AlertDescription>{counterBook.error.message}</AlertDescription>
              </Alert>
            )}
            {counterBook.data && (
              <Alert className="mb-3">
                <AlertDescription>
                  Issued PNR <strong>{counterBook.data.pnr}</strong> · Coach{" "}
                  {counterBook.data.coach} ({counterBook.data.seat_numbers.join(", ")}) · LKR{" "}
                  {counterBook.data.fare_lkr.toLocaleString()}
                </AlertDescription>
              </Alert>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <Field>
                <FieldLabel htmlFor="counter-run">Departure run</FieldLabel>
                <select
                  id="counter-run"
                  value={selectedRunId}
                  onChange={(event) => setCounterRunId(event.target.value)}
                  className="h-9 w-full border border-input bg-background px-2.5 text-sm"
                >
                  {bookableRuns.map((run) => (
                    <option key={run.run_id} value={run.run_id}>
                      {run.run_id} ({run.available_citizen} free · LKR {run.fare_lkr})
                    </option>
                  ))}
                </select>
              </Field>
              <Field>
                <FieldLabel htmlFor="counter-seats">Seats</FieldLabel>
                <Input
                  id="counter-seats"
                  type="number"
                  min={1}
                  max={6}
                  value={counterSeats}
                  onChange={(event) => setCounterSeats(event.target.value)}
                />
              </Field>
              <Field>
                <FieldLabel htmlFor="counter-ref">Counter reference</FieldLabel>
                <Input
                  id="counter-ref"
                  value={counterRef}
                  onChange={(event) => setCounterRef(event.target.value)}
                />
              </Field>
            </div>
          </CardContent>
          <CardFooter>
            <Button type="submit" disabled={!selectedRunId || counterBook.isPending}>
              {counterBook.isPending ? "Issuing…" : "Issue counter ticket"}
            </Button>
          </CardFooter>
        </form>
      </Card>

      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-wrap gap-4">
          <ChoiceToggle
            label="Train"
            choices={trainChoices}
            value={trainFilter}
            onChange={setTrainFilter}
          />
          <ChoiceToggle
            label="Status"
            choices={[
              { value: "all", label: "All" },
              { value: "booked", label: "Booked" },
              { value: "checked_in", label: "Checked in" },
              { value: "cancelled", label: "Cancelled" },
            ]}
            value={statusFilter}
            onChange={setStatusFilter}
          />
        </div>
        <Field className="w-56">
          <FieldLabel htmlFor="pnr-search">Search PNR</FieldLabel>
          <Input
            id="pnr-search"
            placeholder="KE-..."
            value={pnrQuery}
            onChange={(event) => setPnrQuery(event.target.value)}
          />
        </Field>
      </div>

      {(cancelBooking.error || checkinBooking.error) && (
        <Alert variant="destructive">
          <AlertDescription>
            {cancelBooking.error?.message ?? checkinBooking.error?.message}
          </AlertDescription>
        </Alert>
      )}

      <SectionCard
        title="Railway bookings"
        description="Traveller passport/NIC identifiers remain sealed inside the citizen registry."
      >
        {rows.length > 0 ? (
          <Table className="min-w-190">
            <TableHeader>
              <TableRow>
                <TableHead>PNR</TableHead>
                <TableHead>Train</TableHead>
                <TableHead>Date</TableHead>
                <TableHead>Coach & seats</TableHead>
                <TableHead className="text-right">Fare (LKR)</TableHead>
                <TableHead>Channel</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Booked</TableHead>
                <TableHead className="text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((booking) => (
                <TableRow key={booking.pnr}>
                  <TableCell className="font-mono text-xs text-foreground">{booking.pnr}</TableCell>
                  <TableCell>
                    {booking.train_no} · {booking.train_name}
                  </TableCell>
                  <TableCell>{formatColomboDate(booking.date)}</TableCell>
                  <TableCell>
                    {booking.coach} · {booking.seat_numbers.join(", ")}
                  </TableCell>
                  <TableCell className="text-right">{booking.fare_lkr.toLocaleString()}</TableCell>
                  <TableCell>
                    <Badge variant="outline">{booking.channel}</Badge>
                  </TableCell>
                  <TableCell>
                    <Badge variant={booking.status === "cancelled" ? "secondary" : "default"}>
                      {booking.status}
                    </Badge>
                  </TableCell>
                  <TableCell>{formatColomboDateTime(booking.created_at)}</TableCell>
                  <TableCell className="text-right">
                    {booking.status === "booked" && (
                      <div className="flex justify-end gap-1.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={checkinBooking.isPending}
                          onClick={() => checkinBooking.mutate({ pnr: booking.pnr })}
                        >
                          Check in
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          disabled={cancelBooking.isPending}
                          onClick={() => cancelBooking.mutate({ pnr: booking.pnr })}
                        >
                          Cancel
                        </Button>
                      </div>
                    )}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {bookings.isPending ? "Loading railway bookings…" : "No matching railway bookings."}
          </Note>
        )}
      </SectionCard>
    </div>
  );
}

export function CapacityPage() {
  const [tab, setTab] = useState("demand");
  const [trainNo, setTrainNo] = useState("1005");
  const [travelClass, setTravelClass] = useState("second");

  const load = useLoad(trainNo, travelClass);
  const summary = useRailwaysSummary();
  const fleet = useSupervisorTrains();
  const suggestions = useSuggestions();
  const decideSuggestion = useDecideSuggestion();
  const scan = useScan();
  const addCarriage = useAddCarriage();
  const setTrainStatus = useSetTrainStatus();

  const trains = load.data?.trains ?? [];
  const selectedTrain = trains.find((item) => item.train_no === trainNo);
  const trainChoices =
    trains.length > 0
      ? trains.map((item) => ({ value: item.train_no, label: `${item.train_no} ${item.name}` }))
      : [{ value: trainNo, label: `${trainNo} Podi Menike` }];
  const routeLabel = selectedTrain
    ? `${selectedTrain.origin} → ${selectedTrain.destination}`
    : "Kandy → Ella";
  const classLabel = CLASS_CHOICES.find((item) => item.value === travelClass)?.label ?? travelClass;

  const points = load.data?.points ?? [];
  const thresholdPct = Math.round((load.data?.threshold ?? 0.85) * 100);
  const chartData = points.map((point) => ({
    day: formatColomboDate(point.date),
    load: Math.round(point.load_factor * 100),
    run_id: point.run_id,
  }));

  const peakLoad = chartData.reduce((max, item) => Math.max(max, item.load), 0);
  const openSuggestions = (suggestions.data ?? []).filter((item) => item.status === "open");
  const primary = openSuggestions[0] ?? null;
  const others = openSuggestions.slice(1);
  const fleetRows = fleet.data ?? [];

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={`Sri Lanka Railways · ${routeLabel} · next 14 days`}
        title={
          openSuggestions.length > 0
            ? `${openSuggestions.length} capacity ${openSuggestions.length === 1 ? "suggestion" : "suggestions"} ready for review`
            : "Sri Lanka Railways operations"
        }
        description="Manage routes, fares, carriage capacity, disruptions, counter bookings, and PNR check-in."
        action={
          <Button
            type="button"
            variant="outline"
            disabled={scan.isPending}
            onClick={() => scan.mutate()}
          >
            {scan.isPending ? "Scanning…" : "Scan demand"}
          </Button>
        }
      />

      <StatRow
        stats={[
          {
            value: `${peakLoad}%`,
            label: "Peak load in next 14 days",
            tone: peakLoad >= thresholdPct ? "problem" : "default",
          },
          {
            value: `${summary.data?.delayed_runs ?? 0} / ${summary.data?.cancelled_runs ?? 0}`,
            label: "Delayed / Cancelled today",
            tone:
              (summary.data?.delayed_runs ?? 0) + (summary.data?.cancelled_runs ?? 0) > 0
                ? "problem"
                : "default",
          },
          {
            value: String(load.data?.spare_carriages ?? 0),
            label: "Spare carriages at Kandy depot",
          },
          {
            value: `LKR ${(summary.data?.fare_revenue_lkr ?? 0).toLocaleString()}`,
            label: `Ticket revenue (${summary.data?.bookings_total ?? 0} PNRs)`,
          },
        ]}
      />

      <Tabs value={tab} onValueChange={setTab} className="gap-4">
        <TabsList>
          <TabsTrigger value="demand">Demand & runs</TabsTrigger>
          <TabsTrigger value="fleet">Fleet & schedules</TabsTrigger>
          <TabsTrigger value="bookings">Bookings & counter</TabsTrigger>
        </TabsList>

        <TabsContent value="demand" className="flex flex-col gap-4">
          <div className="flex flex-wrap gap-6">
            <ChoiceToggle
              label="Train"
              choices={trainChoices}
              value={trainNo}
              onChange={setTrainNo}
            />
            <ChoiceToggle
              label="Class"
              choices={CLASS_CHOICES}
              value={travelClass}
              onChange={setTravelClass}
            />
          </div>

          <SectionCard
            title="Seats taken per day"
            description={`${trainNo}${selectedTrain ? ` ${selectedTrain.name}` : ""} · ${classLabel} · dashed line = ${thresholdPct}% suggestion threshold`}
          >
            {chartData.length > 0 ? (
              <ChartContainer config={chartConfig} className="aspect-auto h-60 w-full">
                <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16 }}>
                  <CartesianGrid vertical={false} />
                  <XAxis dataKey="day" tickLine={false} axisLine={false} />
                  <YAxis domain={[0, 100]} tickLine={false} axisLine={false} unit="%" />
                  <ChartTooltip content={<ChartTooltipContent />} />
                  <ReferenceLine
                    y={thresholdPct}
                    stroke="var(--destructive)"
                    strokeDasharray="4 4"
                  />
                  <Bar dataKey="load" isAnimationActive={false}>
                    {chartData.map((entry) => (
                      <Cell
                        key={entry.run_id}
                        fill={
                          entry.load >= thresholdPct ? "var(--destructive)" : "var(--color-load)"
                        }
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ChartContainer>
            ) : (
              <Note>
                {load.isPending
                  ? "Loading 14-day demand…"
                  : "No scheduled runs for this train and class."}
              </Note>
            )}
          </SectionCard>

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
                        <TableCell className="text-foreground">
                          {formatColomboDate(point.date)}
                        </TableCell>
                        <TableCell className="flex items-center gap-2">
                          <span>{point.run_id}</span>
                          {cancelled && <Badge variant="destructive">Cancelled</Badge>}
                          {delayed && (
                            <Badge variant="outline">+{point.delay_minutes ?? 0}m delay</Badge>
                          )}
                        </TableCell>
                        <TableCell className="text-right">
                          {point.fare_lkr.toLocaleString()}
                        </TableCell>
                        <TableCell className="text-right">{point.carriages}</TableCell>
                        <TableCell className="text-right">{point.capacity}</TableCell>
                        <TableCell
                          className={
                            loadPct >= thresholdPct
                              ? "text-right font-semibold text-destructive"
                              : "text-right"
                          }
                        >
                          {loadPct}%
                        </TableCell>
                        <TableCell className="text-right">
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
                                  reason:
                                    cancelled || delayed ? undefined : "Operational adjustment",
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
              <Note>{load.isPending ? "Loading live seats…" : "No runs returned."}</Note>
            )}
          </SectionCard>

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
                      {primary.evidence.depart_time.slice(0, 5)} · {primary.evidence.carriage_seats}{" "}
                      seats added ({primary.evidence.seats_for_citizens} for citizens,{" "}
                      {primary.evidence.seats_for_partners} for partners)
                    </Note>
                  </>
                ) : (
                  <Note>
                    All runs are within capacity or suggestions have been decided. Use Scan demand
                    to check again.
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
                          {item.evidence.date} · {Math.round(item.evidence.load_factor * 100)}%
                          taken
                        </ItemTitle>
                        <ItemDescription>{item.target}</ItemDescription>
                      </ItemContent>
                      <ItemActions>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={decideSuggestion.isPending}
                          onClick={() =>
                            decideSuggestion.mutate({ id: item.id, decision: "approve" })
                          }
                        >
                          Approve
                        </Button>
                      </ItemActions>
                    </Item>
                  ))}
                </ItemGroup>
              ) : (
                <Note>
                  Suggestions are made from booking numbers. The decision and your name are
                  recorded.
                </Note>
              )}
            </SectionCard>
          </div>
        </TabsContent>

        <TabsContent value="fleet">
          <FleetSection
            trains={fleetRows}
            onSelectTrain={(selectedNo) => {
              setTrainNo(selectedNo);
              setTab("demand");
            }}
          />
        </TabsContent>

        <TabsContent value="bookings">
          <BookingsSection trains={fleetRows} runs={points} />
        </TabsContent>
      </Tabs>
    </StaffPortal>
  );
}
