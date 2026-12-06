import { useState, type FormEvent } from "react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { LoadPoint, SupervisorTrain } from "@/lib/api";
import { formatColomboDate, formatColomboDateTime } from "@/lib/format";
import {
  useCancelRailBooking,
  useCheckinRailBooking,
  useCreateCounterBooking,
  useSupervisorBookings,
} from "@/lib/queries";

/** Station counter tickets, and the booking list with check-in and cancellation. */
export function BookingsSection({
  trains,
  runs,
}: {
  trains: SupervisorTrain[];
  runs: LoadPoint[];
}) {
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
                  className="h-10 w-full rounded-none border border-transparent border-b-input bg-transparent px-0 text-sm transition-[color,box-shadow] outline-none focus-visible:border-b-ring focus-visible:ring-0"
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
                  <TableCell className="text-right tabular-nums">
                    {booking.fare_lkr.toLocaleString()}
                  </TableCell>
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
