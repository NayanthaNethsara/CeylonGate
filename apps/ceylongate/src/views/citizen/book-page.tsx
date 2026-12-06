import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { SearchIcon, TrainFrontIcon, TreesIcon, UsersIcon } from "lucide-react";
import { SectionCard } from "@/components/section-card";
import { Eyebrow, Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type CitizenManualBookResult } from "@/lib/api";
import { colomboDateInput, formatColomboDate } from "@/lib/format";
import {
  useBookCitizenSafari,
  useBookCitizenTrain,
  useCitizenParks,
  useCitizenProfile,
  useSearchCitizenSlots,
  useSearchCitizenTrains,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const TRAIN_STATIONS = [
  "Colombo Fort",
  "Polgahawela",
  "Peradeniya",
  "Kandy",
  "Hatton",
  "Nanu Oya",
  "Haputale",
  "Ella",
];

const TRAIN_CLASS_OPTIONS = [
  { value: "all", label: "All classes" },
  { value: "first", label: "First class" },
  { value: "second", label: "Second class" },
  { value: "observation", label: "Observation" },
];

const PARTY_SIZE_OPTIONS = [1, 2, 3, 4, 5, 6].map((n) => ({
  value: String(n),
  label: `${n} ${n === 1 ? "person" : "people"}`,
}));

function toggleCompanionNic(current: string[], nicNo: string, checked: boolean): string[] {
  if (checked) {
    return current.includes(nicNo) ? current : [...current, nicNo];
  }
  return current.filter((item) => item !== nicNo);
}

export function BookPage() {
  const defaultDate = colomboDateInput(1);
  const profile = useCitizenProfile();
  const parks = useCitizenParks();

  const [originDraft, setOriginDraft] = useState("");
  const [destinationDraft, setDestinationDraft] = useState("");
  const [trainDateDraft, setTrainDateDraft] = useState(defaultDate);
  const [trainClassDraft, setTrainClassDraft] = useState("all");
  const [trainPaxDraft, setTrainPaxDraft] = useState("1");

  const [trainQuery, setTrainQuery] = useState({
    origin: "",
    destination: "",
    date: defaultDate,
    travelClass: "all",
    pax: 1,
  });

  const [parkDraft, setParkDraft] = useState("yala");
  const [safariDateDraft, setSafariDateDraft] = useState(defaultDate);
  const [safariPaxDraft, setSafariPaxDraft] = useState("1");
  const [safariQuery, setSafariQuery] = useState({
    park: "yala",
    date: defaultDate,
    pax: 1,
  });

  const [selectedCompanions, setSelectedCompanions] = useState<string[]>([]);
  const [lastBooking, setLastBooking] = useState<CitizenManualBookResult | null>(null);

  const trains = useSearchCitizenTrains(trainQuery);
  const slots = useSearchCitizenSlots(safariQuery);
  const bookTrain = useBookCitizenTrain();
  const bookSafari = useBookCitizenSafari();

  const companions = profile.data?.companions ?? [];
  const parkItems = (parks.data ?? []).map((park) => ({
    value: park.park_id,
    label: `${park.name} (${park.district})`,
  }));
  const selectedPark = (parks.data ?? []).find((park) => park.park_id === safariQuery.park);

  function submitTrainSearch(event: FormEvent) {
    event.preventDefault();
    setTrainQuery({
      origin: originDraft,
      destination: destinationDraft,
      date: trainDateDraft,
      travelClass: trainClassDraft,
      pax: Math.max(1, Number(trainPaxDraft) || 1),
    });
  }

  function submitSafariSearch(event: FormEvent) {
    event.preventDefault();
    setSafariQuery({
      park: parkDraft,
      date: safariDateDraft,
      pax: Math.max(1, Number(safariPaxDraft) || 1),
    });
  }

  function handleBookTrain(runId: string) {
    setLastBooking(null);
    const people = Math.max(trainQuery.pax, 1 + selectedCompanions.length);
    bookTrain.mutate(
      { run_id: runId, people, companion_nics: selectedCompanions.slice(0, people - 1) },
      { onSuccess: (result) => setLastBooking(result) },
    );
  }

  function handleBookSafari(slotId: string) {
    setLastBooking(null);
    const people = Math.max(safariQuery.pax, 1 + selectedCompanions.length);
    bookSafari.mutate(
      { slot_id: slotId, people, companion_nics: selectedCompanions.slice(0, people - 1) },
      { onSuccess: (result) => setLastBooking(result) },
    );
  }

  const actionError = bookTrain.error ?? bookSafari.error;

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow="සෘජු වෙන්කිරීම් · Direct Services"
          title="Search & book train seats or safari permits"
          description="Use standard government booking services directly with your citizen quota at LKR 0 platform fee."
        />

        {actionError && (
          <Alert variant="destructive" lang="en" role="alert">
            <AlertTitle>Booking could not be completed</AlertTitle>
            <AlertDescription>{actionError.message}</AlertDescription>
          </Alert>
        )}

        {lastBooking && (
          <Alert role="status" lang="en">
            <AlertTitle className="font-mono text-primary">
              Confirmed · {lastBooking.pnr ?? lastBooking.permit_no ?? lastBooking.booking_id}
            </AlertTitle>
            <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {lastBooking.pnr
                  ? `Reserved ${lastBooking.seats ?? 1} seat(s)${lastBooking.coach ? ` in Coach ${lastBooking.coach}` : ""}${lastBooking.seat_numbers?.length ? ` (${lastBooking.seat_numbers.join(", ")})` : ""}.`
                  : `Issued safari permit for ${lastBooking.pax ?? 1} visitor(s).`}
              </span>
              <Link
                to="/citizen/bookings"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                View in Bookings &amp; Permits
              </Link>
            </AlertDescription>
          </Alert>
        )}

        {companions.length > 0 && (
          <SectionCard title="Travel party (optional)">
            <div lang="en" className="flex flex-col gap-2">
              <Note className="flex items-center gap-1.5">
                <UsersIcon className="size-3.5" aria-hidden="true" />
                Select saved family members to include on your next ticket or permit.
              </Note>
              <div className="flex flex-wrap gap-4 pt-1">
                {companions.map((companion) => {
                  const id = `comp-${companion.nic_no}`;
                  const checked = selectedCompanions.includes(companion.nic_no);
                  return (
                    <div key={companion.nic_no} className="flex items-center gap-2 text-sm">
                      <Checkbox
                        id={id}
                        checked={checked}
                        onCheckedChange={(value) =>
                          setSelectedCompanions((prev) =>
                            toggleCompanionNic(prev, companion.nic_no, value === true),
                          )
                        }
                      />
                      <Label htmlFor={id} className="font-normal">
                        {companion.name} ({companion.relation})
                      </Label>
                    </div>
                  );
                })}
              </div>
            </div>
          </SectionCard>
        )}

        <Tabs defaultValue="trains" className="flex flex-col gap-4">
          <TabsList>
            <TabsTrigger value="trains">
              <TrainFrontIcon aria-hidden="true" />
              Train Tickets
            </TabsTrigger>
            <TabsTrigger value="safari">
              <TreesIcon aria-hidden="true" />
              Safari Permits
            </TabsTrigger>
          </TabsList>

          <TabsContent value="trains" className="flex flex-col gap-4">
            <Card>
              <CardContent className="pt-5">
                <search>
                  <form
                    onSubmit={submitTrainSearch}
                    aria-label="Search trains"
                    className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6 lg:items-end"
                  >
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-origin">Origin station</Label>
                      <Input
                        id="train-origin"
                        name="origin"
                        list="citizen-rail-stations"
                        placeholder="Any origin"
                        value={originDraft}
                        onChange={(event) => setOriginDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-destination">Destination station</Label>
                      <Input
                        id="train-destination"
                        name="destination"
                        list="citizen-rail-stations"
                        placeholder="Any destination"
                        value={destinationDraft}
                        onChange={(event) => setDestinationDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-date">Travel date</Label>
                      <Input
                        id="train-date"
                        name="date"
                        type="date"
                        value={trainDateDraft}
                        onChange={(event) => setTrainDateDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-class">Travel class</Label>
                      <Select
                        items={TRAIN_CLASS_OPTIONS}
                        value={trainClassDraft}
                        onValueChange={(next) => next && setTrainClassDraft(next)}
                      >
                        <SelectTrigger id="train-class" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {TRAIN_CLASS_OPTIONS.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-pax">Seats needed</Label>
                      <Select
                        items={PARTY_SIZE_OPTIONS}
                        value={trainPaxDraft}
                        onValueChange={(next) => next && setTrainPaxDraft(next)}
                      >
                        <SelectTrigger id="train-pax" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {PARTY_SIZE_OPTIONS.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <Button type="submit" disabled={trains.isFetching}>
                      <SearchIcon aria-hidden="true" />
                      {trains.isFetching ? "Searching…" : "Search trains"}
                    </Button>
                  </form>
                </search>
                <datalist id="citizen-rail-stations">
                  {TRAIN_STATIONS.map((station) => (
                    <option key={station} value={station} />
                  ))}
                </datalist>
              </CardContent>
            </Card>

            {trains.error && (
              <Alert variant="destructive" role="alert" lang="en">
                <AlertDescription>{trains.error.message}</AlertDescription>
              </Alert>
            )}

            <div className="flex flex-col gap-3">
              {trains.isPending ? (
                <Note lang="en">Loading available trains…</Note>
              ) : (trains.data?.length ?? 0) === 0 ? (
                <Card>
                  <CardContent className="py-8">
                    <Note lang="en">
                      No train runs matched your filters. Try clearing origin/destination or picking
                      another date.
                    </Note>
                  </CardContent>
                </Card>
              ) : (
                trains.data?.map((run) => {
                  const isCancelled = run.status === "cancelled";
                  const seatCount = Math.max(trainQuery.pax, 1 + selectedCompanions.length);
                  const enoughSeats = run.available_for_you >= seatCount;
                  const isBookingThis =
                    bookTrain.isPending && bookTrain.variables?.run_id === run.run_id;

                  return (
                    <Card key={run.run_id}>
                      <CardContent className="flex flex-wrap items-center justify-between gap-4 py-4">
                        <div className="flex min-w-60 flex-1 flex-col gap-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Eyebrow>
                              {run.train_no} · {run.class}
                            </Eyebrow>
                            <Badge variant={isCancelled ? "destructive" : "secondary"}>
                              {run.status}
                              {run.delay_minutes > 0 ? ` (+${run.delay_minutes}m)` : ""}
                            </Badge>
                            {run.platform && (
                              <span className="font-mono text-xs text-muted-foreground">
                                Platform {run.platform}
                              </span>
                            )}
                          </div>
                          <span className="text-base font-semibold text-foreground">
                            {run.name} · {run.origin} to {run.destination}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {formatColomboDate(run.date)} · {run.depart_time}–{run.arrive_time} ·{" "}
                            {run.stops.join(" · ")}
                          </span>
                        </div>
                        <div className="flex items-center gap-4">
                          <div className="text-right">
                            <div className="font-mono text-sm font-semibold text-foreground">
                              LKR {run.fare_lkr.toLocaleString()} / seat
                            </div>
                            <div className="text-xs text-muted-foreground">
                              {run.available_for_you} citizen seat(s) free
                            </div>
                          </div>
                          <Button
                            type="button"
                            disabled={isCancelled || !enoughSeats || bookTrain.isPending}
                            onClick={() => handleBookTrain(run.run_id)}
                          >
                            {isBookingThis
                              ? "Booking…"
                              : isCancelled
                                ? "Cancelled"
                                : !enoughSeats
                                  ? "Insufficient seats"
                                  : `Book ${seatCount} seat${seatCount === 1 ? "" : "s"}`}
                          </Button>
                        </div>
                      </CardContent>
                    </Card>
                  );
                })
              )}
            </div>
          </TabsContent>

          <TabsContent value="safari" className="flex flex-col gap-4">
            <Card>
              <CardContent className="flex flex-col gap-4 pt-5">
                <search>
                  <form
                    onSubmit={submitSafariSearch}
                    aria-label="Search safari slots"
                    className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end"
                  >
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="safari-park">National park</Label>
                      <Select
                        items={
                          parkItems.length > 0
                            ? parkItems
                            : [{ value: "yala", label: "Yala National Park" }]
                        }
                        value={parkDraft}
                        onValueChange={(next) => next && setParkDraft(next)}
                      >
                        <SelectTrigger id="safari-park" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {(parkItems.length > 0
                            ? parkItems
                            : [{ value: "yala", label: "Yala National Park" }]
                          ).map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="safari-date">Safari date</Label>
                      <Input
                        id="safari-date"
                        name="date"
                        type="date"
                        required
                        value={safariDateDraft}
                        onChange={(event) => setSafariDateDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="safari-pax">Visitors (1 jeep)</Label>
                      <Select
                        items={PARTY_SIZE_OPTIONS}
                        value={safariPaxDraft}
                        onValueChange={(next) => next && setSafariPaxDraft(next)}
                      >
                        <SelectTrigger id="safari-pax" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {PARTY_SIZE_OPTIONS.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <Button type="submit" disabled={slots.isFetching}>
                      <SearchIcon aria-hidden="true" />
                      {slots.isFetching ? "Checking…" : "Check safari slots"}
                    </Button>
                  </form>
                </search>

                {selectedPark && (
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border/50 pt-3 text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">{selectedPark.name}</span>
                    <span>
                      Citizen entry: LKR {selectedPark.entry_fee_citizen_lkr.toLocaleString()}
                    </span>
                    <span>Jeep fee: LKR {selectedPark.jeep_fee_lkr.toLocaleString()}</span>
                    <span>Highlights: {selectedPark.highlights.join(", ")}</span>
                  </div>
                )}
              </CardContent>
            </Card>

            {slots.error && (
              <Alert variant="destructive" role="alert" lang="en">
                <AlertDescription>{slots.error.message}</AlertDescription>
              </Alert>
            )}

            <div className="grid gap-3 md:grid-cols-2">
              {slots.isPending ? (
                <Note lang="en">Checking safari availability…</Note>
              ) : (slots.data?.length ?? 0) === 0 ? (
                <Card className="md:col-span-2">
                  <CardContent className="py-8">
                    <Note lang="en">
                      No safari slots found for this park and date. Try another date.
                    </Note>
                  </CardContent>
                </Card>
              ) : (
                slots.data?.map((slot) => {
                  const isClosed = slot.block_status !== "open";
                  const peopleCount = Math.max(safariQuery.pax, 1 + selectedCompanions.length);
                  const isBookingThis =
                    bookSafari.isPending && bookSafari.variables?.slot_id === slot.slot_id;

                  return (
                    <Card key={slot.slot_id}>
                      <CardContent className="flex items-center justify-between gap-4 py-4">
                        <div className="flex min-w-0 flex-col gap-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Eyebrow>
                              {formatColomboDate(slot.date)} · {slot.session}
                            </Eyebrow>
                            <Badge variant={isClosed ? "destructive" : "secondary"}>
                              {slot.block_status}
                            </Badge>
                          </div>
                          <span className="text-base font-semibold text-foreground">
                            {slot.block_name}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {slot.available_for_you} citizen jeep slot(s) remaining
                          </span>
                        </div>
                        <Button
                          type="button"
                          disabled={isClosed || slot.available_for_you < 1 || bookSafari.isPending}
                          onClick={() => handleBookSafari(slot.slot_id)}
                        >
                          {isBookingThis
                            ? "Issuing…"
                            : isClosed
                              ? "Closed"
                              : `Book (${peopleCount})`}
                        </Button>
                      </CardContent>
                    </Card>
                  );
                })
              )}
            </div>
          </TabsContent>
        </Tabs>
      </main>
    </CitizenLayout>
  );
}
