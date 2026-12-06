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
import { colomboDateInput } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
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

function toggleCompanionNic(current: string[], nicNo: string, checked: boolean): string[] {
  if (checked) {
    return current.includes(nicNo) ? current : [...current, nicNo];
  }
  return current.filter((item) => item !== nicNo);
}

export function BookPage() {
  const { t, formatDate, formatCurrency, formatStatus, localizeApiError } = useI18n();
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

  const trainClassOptions = [
    { value: "all", label: t("book.classAll") },
    { value: "first", label: t("book.classFirst") },
    { value: "second", label: t("book.classSecond") },
    { value: "observation", label: t("book.classObservation") },
  ];

  const partySizeOptions = [1, 2, 3, 4, 5, 6].map((n) => ({
    value: String(n),
    label: t(n === 1 ? "book.personSingular" : "book.personPlural", { count: n }),
  }));

  const companions = profile.data?.companions ?? [];
  const parkItems = (parks.data ?? []).map((park) => ({
    value: park.park_id,
    label: `${park.name} (${park.district})`,
  }));
  const fallbackParkItems =
    parkItems.length > 0 ? parkItems : [{ value: "yala", label: "Yala National Park" }];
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
          eyebrow={t("book.eyebrow")}
          title={t("book.title")}
          description={t("book.description")}
        />

        {actionError && (
          <Alert variant="destructive" role="alert">
            <AlertTitle>{t("book.errorTitle")}</AlertTitle>
            <AlertDescription>{localizeApiError(actionError)}</AlertDescription>
          </Alert>
        )}

        {lastBooking && (
          <Alert role="status">
            <AlertTitle className="font-mono text-primary">
              {t("book.confirmedTitle", {
                ref: lastBooking.pnr ?? lastBooking.permit_no ?? lastBooking.booking_id,
              })}
            </AlertTitle>
            <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {lastBooking.pnr
                  ? t("book.confirmedTrain", {
                      count: lastBooking.seats ?? 1,
                      coach: lastBooking.coach ? ` (${lastBooking.coach})` : "",
                      seats: lastBooking.seat_numbers?.length
                        ? ` · ${lastBooking.seat_numbers.join(", ")}`
                        : "",
                    })
                  : t("book.confirmedSafari", { count: lastBooking.pax ?? 1 })}
              </span>
              <Link
                to="/citizen/bookings"
                className={buttonVariants({ variant: "outline", size: "sm" })}
              >
                {t("book.viewInBookings")}
              </Link>
            </AlertDescription>
          </Alert>
        )}

        {companions.length > 0 && (
          <SectionCard title={t("book.partyTitle")}>
            <div className="flex flex-col gap-2">
              <Note className="flex items-center gap-1.5">
                <UsersIcon className="size-3.5" aria-hidden="true" />
                {t("book.partyHint")}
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
              {t("book.tabTrains")}
            </TabsTrigger>
            <TabsTrigger value="safari">
              <TreesIcon aria-hidden="true" />
              {t("book.tabSafari")}
            </TabsTrigger>
          </TabsList>

          <TabsContent value="trains" className="flex flex-col gap-4">
            <Card>
              <CardContent className="pt-5">
                <search>
                  <form
                    onSubmit={submitTrainSearch}
                    aria-label={t("book.searchTrains")}
                    className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6 lg:items-end"
                  >
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-origin">{t("book.originLabel")}</Label>
                      <Input
                        id="train-origin"
                        name="origin"
                        list="citizen-rail-stations"
                        placeholder={t("book.originPlaceholder")}
                        value={originDraft}
                        onChange={(event) => setOriginDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-destination">{t("book.destinationLabel")}</Label>
                      <Input
                        id="train-destination"
                        name="destination"
                        list="citizen-rail-stations"
                        placeholder={t("book.destinationPlaceholder")}
                        value={destinationDraft}
                        onChange={(event) => setDestinationDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-date">{t("book.travelDateLabel")}</Label>
                      <Input
                        id="train-date"
                        name="date"
                        type="date"
                        value={trainDateDraft}
                        onChange={(event) => setTrainDateDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-class">{t("book.classLabel")}</Label>
                      <Select
                        items={trainClassOptions}
                        value={trainClassDraft}
                        onValueChange={(next) => next && setTrainClassDraft(next)}
                      >
                        <SelectTrigger id="train-class" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {trainClassOptions.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="train-pax">{t("book.seatsLabel")}</Label>
                      <Select
                        items={partySizeOptions}
                        value={trainPaxDraft}
                        onValueChange={(next) => next && setTrainPaxDraft(next)}
                      >
                        <SelectTrigger id="train-pax" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {partySizeOptions.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <Button type="submit" disabled={trains.isFetching}>
                      <SearchIcon aria-hidden="true" />
                      {trains.isFetching ? t("book.searchingTrains") : t("book.searchTrains")}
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
              <Alert variant="destructive" role="alert">
                <AlertDescription>{localizeApiError(trains.error)}</AlertDescription>
              </Alert>
            )}

            <div className="flex flex-col gap-3">
              {trains.isPending ? (
                <Note>{t("book.loadingTrains")}</Note>
              ) : (trains.data?.length ?? 0) === 0 ? (
                <Card>
                  <CardContent className="py-8">
                    <Note>{t("book.noTrains")}</Note>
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
                              {formatStatus(run.status)}
                              {run.delay_minutes > 0 ? ` (+${run.delay_minutes}m)` : ""}
                            </Badge>
                            {run.platform && (
                              <span className="font-mono text-xs text-muted-foreground">
                                {t("book.platform", { platform: run.platform })}
                              </span>
                            )}
                          </div>
                          <span className="text-base font-semibold text-foreground">
                            {run.name} · {run.origin} → {run.destination}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {formatDate(run.date)} · {run.depart_time}–{run.arrive_time} ·{" "}
                            {run.stops.join(" · ")}
                          </span>
                        </div>
                        <div className="flex items-center gap-4">
                          <div className="text-right">
                            <div className="font-mono text-sm font-semibold text-foreground">
                              {t("book.perSeat", { fare: formatCurrency(run.fare_lkr) })}
                            </div>
                            <div className="text-xs text-muted-foreground">
                              {t("book.seatsFree", { count: run.available_for_you })}
                            </div>
                          </div>
                          <Button
                            type="button"
                            disabled={isCancelled || !enoughSeats || bookTrain.isPending}
                            onClick={() => handleBookTrain(run.run_id)}
                          >
                            {isBookingThis
                              ? t("book.bookingBusy")
                              : isCancelled
                                ? formatStatus("cancelled")
                                : !enoughSeats
                                  ? t("book.insufficientSeats")
                                  : t("book.bookSeats", { count: seatCount })}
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
                    aria-label={t("book.checkSlots")}
                    className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 lg:items-end"
                  >
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="safari-park">{t("book.parkLabel")}</Label>
                      <Select
                        items={fallbackParkItems}
                        value={parkDraft}
                        onValueChange={(next) => next && setParkDraft(next)}
                      >
                        <SelectTrigger id="safari-park" className="w-full">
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
                      <Label htmlFor="safari-date">{t("book.safariDateLabel")}</Label>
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
                      <Label htmlFor="safari-pax">{t("book.visitorsLabel")}</Label>
                      <Select
                        items={partySizeOptions}
                        value={safariPaxDraft}
                        onValueChange={(next) => next && setSafariPaxDraft(next)}
                      >
                        <SelectTrigger id="safari-pax" className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          {partySizeOptions.map((item) => (
                            <SelectItem key={item.value} value={item.value}>
                              {item.label}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </div>
                    <Button type="submit" disabled={slots.isFetching}>
                      <SearchIcon aria-hidden="true" />
                      {slots.isFetching ? t("book.checkingSlots") : t("book.checkSlots")}
                    </Button>
                  </form>
                </search>

                {selectedPark && (
                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 border-t border-border/50 pt-3 text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">{selectedPark.name}</span>
                    <span>
                      {t("book.citizenEntryFee", {
                        fee: formatCurrency(selectedPark.entry_fee_citizen_lkr),
                      })}
                    </span>
                    <span>
                      {t("book.jeepFee", { fee: formatCurrency(selectedPark.jeep_fee_lkr) })}
                    </span>
                    <span>
                      {t("book.highlights", { items: selectedPark.highlights.join(", ") })}
                    </span>
                  </div>
                )}
              </CardContent>
            </Card>

            {slots.error && (
              <Alert variant="destructive" role="alert">
                <AlertDescription>{localizeApiError(slots.error)}</AlertDescription>
              </Alert>
            )}

            <div className="grid gap-3 md:grid-cols-2">
              {slots.isPending ? (
                <Note>{t("book.loadingSlots")}</Note>
              ) : (slots.data?.length ?? 0) === 0 ? (
                <Card className="md:col-span-2">
                  <CardContent className="py-8">
                    <Note>{t("book.noSlots")}</Note>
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
                              {formatDate(slot.date)} · {formatStatus(slot.session)}
                            </Eyebrow>
                            <Badge variant={isClosed ? "destructive" : "secondary"}>
                              {formatStatus(slot.block_status)}
                            </Badge>
                          </div>
                          <span className="text-base font-semibold text-foreground">
                            {slot.block_name}
                          </span>
                          <span className="text-xs text-muted-foreground">
                            {t("book.slotsRemaining", { count: slot.available_for_you })}
                          </span>
                        </div>
                        <Button
                          type="button"
                          disabled={isClosed || slot.available_for_you < 1 || bookSafari.isPending}
                          onClick={() => handleBookSafari(slot.slot_id)}
                        >
                          {isBookingThis
                            ? t("book.issuing")
                            : isClosed
                              ? formatStatus("closed")
                              : t("book.bookPermit", { count: peopleCount })}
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
