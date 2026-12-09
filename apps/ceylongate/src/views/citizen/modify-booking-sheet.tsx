import { useState, type FormEvent } from "react";
import { SearchIcon } from "lucide-react";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { type Booking } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import {
  useCitizenParks,
  useRebookCitizenTrain,
  useRescheduleCitizenSafari,
  useSearchCitizenSlots,
  useSearchCitizenTrains,
} from "@/lib/queries";

const KNOWN_PARKS = ["yala", "udawalawe", "wilpattu", "horton"] as const;

function parkFromSlotId(target: string): string {
  const prefix = target.split("-")[0]?.toLowerCase() ?? "";
  return KNOWN_PARKS.includes(prefix as (typeof KNOWN_PARKS)[number]) ? prefix : "yala";
}

function TrainRebookBody({
  booking,
  onCompleted,
}: {
  booking: Booking;
  onCompleted: (kind: "rebooked", ref: string, target: string) => void;
}) {
  const { t, formatDate, formatCurrency, formatStatus, localizeApiError } = useI18n();
  const [originDraft, setOriginDraft] = useState("");
  const [destinationDraft, setDestinationDraft] = useState("");
  const [dateDraft, setDateDraft] = useState(booking.service_date);
  const [classDraft, setClassDraft] = useState("all");

  const [query, setQuery] = useState({
    origin: "",
    destination: "",
    date: booking.service_date,
    travelClass: "all",
    pax: booking.units,
  });

  const trains = useSearchCitizenTrains({ ...query, enabled: true });
  const rebook = useRebookCitizenTrain();

  const classOptions = [
    { value: "all", label: t("book.classAll") },
    { value: "first", label: t("book.classFirst") },
    { value: "second", label: t("book.classSecond") },
    { value: "observation", label: t("book.classObservation") },
  ];

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setQuery({
      origin: originDraft,
      destination: destinationDraft,
      date: dateDraft,
      travelClass: classDraft,
      pax: booking.units,
    });
  }

  return (
    <div className="flex flex-col gap-4">
      {rebook.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(rebook.error)}</AlertDescription>
        </Alert>
      )}

      <search>
        <form
          onSubmit={submitSearch}
          aria-label={t("book.searchTrains")}
          className="grid gap-3 border bg-muted/30 p-3 sm:grid-cols-2"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="rebook-origin">{t("book.originLabel")}</Label>
            <Input
              id="rebook-origin"
              name="origin"
              placeholder={t("book.originPlaceholder")}
              value={originDraft}
              onChange={(event) => setOriginDraft(event.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="rebook-destination">{t("book.destinationLabel")}</Label>
            <Input
              id="rebook-destination"
              name="destination"
              placeholder={t("book.destinationPlaceholder")}
              value={destinationDraft}
              onChange={(event) => setDestinationDraft(event.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="rebook-date">{t("book.travelDateLabel")}</Label>
            <Input
              id="rebook-date"
              name="date"
              type="date"
              value={dateDraft}
              onChange={(event) => setDateDraft(event.target.value)}
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="rebook-class">{t("book.classLabel")}</Label>
            <Select
              items={classOptions}
              value={classDraft}
              onValueChange={(next) => next && setClassDraft(next)}
            >
              <SelectTrigger id="rebook-class" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {classOptions.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button type="submit" disabled={trains.isFetching} className="sm:col-span-2">
            <SearchIcon aria-hidden="true" />
            {trains.isFetching ? t("book.searchingTrains") : t("book.searchTrains")}
          </Button>
        </form>
      </search>

      {trains.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(trains.error)}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-2.5">
        {trains.isPending ? (
          <Note>{t("book.loadingTrains")}</Note>
        ) : (trains.data?.length ?? 0) === 0 ? (
          <Note>{t("book.noTrains")}</Note>
        ) : (
          trains.data?.map((run) => {
            const isCurrent = run.run_id === booking.target;
            const isCancelled = run.status === "cancelled";
            const enoughSeats = run.available_for_you >= booking.units;
            const isMovingThis = rebook.isPending && rebook.variables?.new_run_id === run.run_id;

            return (
              <Card key={run.run_id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                  <div className="flex min-w-48 flex-1 flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Eyebrow>
                        {run.train_no} · {run.class}
                      </Eyebrow>
                      <Badge variant={isCancelled ? "destructive" : "secondary"}>
                        {formatStatus(run.status)}
                      </Badge>
                    </div>
                    <span className="text-sm font-semibold text-foreground">
                      {run.name} · {run.origin} → {run.destination}
                    </span>
                    <span className="text-xs text-muted-foreground">
                      {formatDate(run.date)} · {run.depart_time}–{run.arrive_time} ·{" "}
                      {formatCurrency(run.fare_lkr)} ·{" "}
                      {t("book.seatsFree", { count: run.available_for_you })}
                    </span>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    disabled={isCurrent || isCancelled || !enoughSeats || rebook.isPending}
                    onClick={() =>
                      rebook.mutate(
                        { bookingId: booking.id, new_run_id: run.run_id },
                        {
                          onSuccess: () => onCompleted("rebooked", booking.sandbox_ref, run.run_id),
                        },
                      )
                    }
                  >
                    {isMovingThis
                      ? t("bookings.moving")
                      : isCurrent
                        ? t("bookings.currentSelection")
                        : isCancelled
                          ? formatStatus("cancelled")
                          : !enoughSeats
                            ? t("book.insufficientSeats")
                            : t("bookings.moveToTrain")}
                  </Button>
                </CardContent>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}

function SafariRescheduleBody({
  booking,
  onCompleted,
}: {
  booking: Booking;
  onCompleted: (kind: "rescheduled", ref: string, target: string) => void;
}) {
  const { t, formatDate, formatStatus, localizeApiError } = useI18n();
  const parks = useCitizenParks();
  const initialPark = parkFromSlotId(booking.target);

  const [parkDraft, setParkDraft] = useState(initialPark);
  const [dateDraft, setDateDraft] = useState(booking.service_date);
  const [query, setQuery] = useState({
    park: initialPark,
    date: booking.service_date,
  });

  const slots = useSearchCitizenSlots({ ...query, enabled: true });
  const reschedule = useRescheduleCitizenSafari();

  const parkItems = (parks.data ?? []).map((park) => ({
    value: park.park_id,
    label: `${park.name} (${park.district})`,
  }));
  const fallbackParkItems =
    parkItems.length > 0 ? parkItems : [{ value: initialPark, label: initialPark }];

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setQuery({ park: parkDraft, date: dateDraft });
  }

  return (
    <div className="flex flex-col gap-4">
      {reschedule.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(reschedule.error)}</AlertDescription>
        </Alert>
      )}

      <search>
        <form
          onSubmit={submitSearch}
          aria-label={t("book.checkSlots")}
          className="grid gap-3 border bg-muted/30 p-3 sm:grid-cols-2"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="reschedule-park">{t("book.parkLabel")}</Label>
            <Select
              items={fallbackParkItems}
              value={parkDraft}
              onValueChange={(next) => next && setParkDraft(next)}
            >
              <SelectTrigger id="reschedule-park" className="w-full">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {fallbackParkItems.map((item) => (
                  <SelectItem key={item.value} value={item.value}>
                    {item.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="reschedule-date">{t("book.safariDateLabel")}</Label>
            <Input
              id="reschedule-date"
              name="date"
              type="date"
              required
              value={dateDraft}
              onChange={(event) => setDateDraft(event.target.value)}
            />
          </div>
          <Button type="submit" disabled={slots.isFetching} className="sm:col-span-2">
            <SearchIcon aria-hidden="true" />
            {slots.isFetching ? t("book.checkingSlots") : t("book.checkSlots")}
          </Button>
        </form>
      </search>

      {slots.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(slots.error)}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-2.5">
        {slots.isPending ? (
          <Note>{t("book.loadingSlots")}</Note>
        ) : (slots.data?.length ?? 0) === 0 ? (
          <Note>{t("book.noSlots")}</Note>
        ) : (
          slots.data?.map((slot) => {
            const isCurrent = slot.slot_id === booking.target;
            const isClosed = slot.block_status !== "open";
            const isMovingThis =
              reschedule.isPending && reschedule.variables?.new_slot_id === slot.slot_id;

            return (
              <Card key={slot.slot_id}>
                <CardContent className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                  <div className="flex min-w-48 flex-1 flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Eyebrow>
                        {formatDate(slot.date)} · {formatStatus(slot.session)}
                      </Eyebrow>
                      <Badge variant={isClosed ? "destructive" : "secondary"}>
                        {formatStatus(slot.block_status)}
                      </Badge>
                    </div>
                    <span className="text-sm font-semibold text-foreground">{slot.block_name}</span>
                    <span className="text-xs text-muted-foreground">
                      {t("book.slotsRemaining", { count: slot.available_for_you })}
                    </span>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    disabled={
                      isCurrent || isClosed || slot.available_for_you < 1 || reschedule.isPending
                    }
                    onClick={() =>
                      reschedule.mutate(
                        { bookingId: booking.id, new_slot_id: slot.slot_id },
                        {
                          onSuccess: () =>
                            onCompleted("rescheduled", booking.sandbox_ref, slot.slot_id),
                        },
                      )
                    }
                  >
                    {isMovingThis
                      ? t("bookings.moving")
                      : isCurrent
                        ? t("bookings.currentSelection")
                        : isClosed
                          ? formatStatus("closed")
                          : t("bookings.moveToSlot")}
                  </Button>
                </CardContent>
              </Card>
            );
          })
        )}
      </div>
    </div>
  );
}

export function ModifyBookingSheet({
  booking,
  onOpenChange,
  onCompleted,
}: {
  booking: Booking | null;
  onOpenChange: (open: boolean) => void;
  onCompleted: (kind: "rebooked" | "rescheduled", ref: string, target: string) => void;
}) {
  const { t, formatDate } = useI18n();
  const isTrain = booking?.service === "railways";

  return (
    <Sheet open={Boolean(booking)} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="flex w-full flex-col gap-0 p-0 data-[side=right]:sm:max-w-xl"
      >
        <SheetHeader className="border-b border-border/60 px-6 py-4">
          <SheetTitle>
            {isTrain ? t("bookings.rebookTitle") : t("bookings.rescheduleTitle")}
          </SheetTitle>
          {booking && (
            <SheetDescription>
              {isTrain
                ? t("bookings.rebookDescription", {
                    ref: booking.sandbox_ref,
                    count: booking.units,
                  })
                : t("bookings.rescheduleDescription", { ref: booking.sandbox_ref })}
            </SheetDescription>
          )}
        </SheetHeader>

        <div className="flex-1 overflow-y-auto px-6 py-4">
          {booking && (
            <div className="flex flex-col gap-4">
              <p className="font-mono text-xs text-muted-foreground">
                {t("bookings.currentBooking", {
                  target: booking.target,
                  date: formatDate(booking.service_date),
                })}
              </p>
              {isTrain ? (
                <TrainRebookBody
                  key={booking.id}
                  booking={booking}
                  onCompleted={(kind, ref, target) => {
                    onCompleted(kind, ref, target);
                    onOpenChange(false);
                  }}
                />
              ) : (
                <SafariRescheduleBody
                  key={booking.id}
                  booking={booking}
                  onCompleted={(kind, ref, target) => {
                    onCompleted(kind, ref, target);
                    onOpenChange(false);
                  }}
                />
              )}
            </div>
          )}
        </div>

        <SheetFooter className="border-t border-border/60 px-6 py-3">
          <Button type="button" variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.close")}
          </Button>
        </SheetFooter>
      </SheetContent>
    </Sheet>
  );
}
