import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { ArrowLeftIcon, SearchIcon } from "lucide-react";
import { Eyebrow, Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { type CitizenManualBookResult } from "@/lib/api";
import { colomboDateInput } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { useBookCitizenTrain, useSearchCitizenTrains } from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";
import { TravelPartyStep } from "@/views/citizen/services/travel-party-step";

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

export function RailwaysServicePage() {
  const { t, formatDate, formatCurrency, formatStatus, localizeApiError } = useI18n();
  const defaultDate = colomboDateInput(1);

  const [originDraft, setOriginDraft] = useState("");
  const [destinationDraft, setDestinationDraft] = useState("");
  const [dateDraft, setDateDraft] = useState(defaultDate);
  const [classDraft, setClassDraft] = useState("all");
  const [paxDraft, setPaxDraft] = useState("1");

  const [query, setQuery] = useState({
    origin: "",
    destination: "",
    date: defaultDate,
    travelClass: "all",
    pax: 1,
  });

  const [partyRunId, setPartyRunId] = useState<string | null>(null);
  const [lastBooking, setLastBooking] = useState<CitizenManualBookResult | null>(null);

  const trains = useSearchCitizenTrains(query);
  const bookTrain = useBookCitizenTrain();

  const classOptions = [
    { value: "all", label: t("book.classAll") },
    { value: "first", label: t("book.classFirst") },
    { value: "second", label: t("book.classSecond") },
    { value: "observation", label: t("book.classObservation") },
  ];

  const partySizeOptions = [1, 2, 3, 4, 5, 6].map((n) => ({
    value: String(n),
    label: t(n === 1 ? "book.personSingular" : "book.personPlural", { count: n }),
  }));

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setQuery({
      origin: originDraft,
      destination: destinationDraft,
      date: dateDraft,
      travelClass: classDraft,
      pax: Math.max(1, Number(paxDraft) || 1),
    });
  }

  function bookTrainFor(runId: string, companionNics: string[]) {
    setLastBooking(null);
    bookTrain.mutate(
      { run_id: runId, people: query.pax, companion_nics: companionNics },
      {
        onSuccess: (result) => {
          setPartyRunId(null);
          setLastBooking(result);
        },
      },
    );
  }

  // One seat books straight away; more seats first ask who is travelling.
  function handleBookTrain(runId: string) {
    if (query.pax > 1) setPartyRunId(runId);
    else bookTrainFor(runId, []);
  }

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8"
      >
        <div>
          <Link
            to="/citizen/services"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-muted-foreground hover:text-foreground"
          >
            <ArrowLeftIcon className="size-3.5" aria-hidden="true" />
            {t("services.backToServices")}
          </Link>
        </div>

        <PageHeader
          eyebrow={t("services.railways.department")}
          title={t("services.railways.title")}
          description={t("services.railways.description")}
        />

        {bookTrain.error && (
          <Alert variant="destructive" role="alert">
            <AlertTitle>{t("book.errorTitle")}</AlertTitle>
            <AlertDescription>{localizeApiError(bookTrain.error)}</AlertDescription>
          </Alert>
        )}

        {lastBooking && (
          <Alert role="status">
            <AlertTitle className="font-mono text-primary">
              {t("book.confirmedTitle", {
                ref: lastBooking.pnr ?? lastBooking.booking_id,
              })}
            </AlertTitle>
            <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
              <span>
                {t("book.confirmedTrain", {
                  count: lastBooking.seats ?? 1,
                  coach: lastBooking.coach ? ` (${lastBooking.coach})` : "",
                  seats: lastBooking.seat_numbers?.length
                    ? ` · ${lastBooking.seat_numbers.join(", ")}`
                    : "",
                })}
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

        <Card>
          <CardContent className="pt-5">
            <search>
              <form
                onSubmit={submitSearch}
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
                    value={dateDraft}
                    onChange={(event) => setDateDraft(event.target.value)}
                  />
                </div>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="train-class">{t("book.classLabel")}</Label>
                  <Select
                    items={classOptions}
                    value={classDraft}
                    onValueChange={(next) => next && setClassDraft(next)}
                  >
                    <SelectTrigger id="train-class" className="w-full">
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
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="train-pax">{t("book.seatsLabel")}</Label>
                  <Select
                    items={partySizeOptions}
                    value={paxDraft}
                    onValueChange={(next) => next && setPaxDraft(next)}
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
              const seatCount = query.pax;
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
                        disabled={
                          isCancelled ||
                          !enoughSeats ||
                          bookTrain.isPending ||
                          partyRunId === run.run_id
                        }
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
                  {partyRunId === run.run_id && (
                    <TravelPartyStep
                      seats={seatCount}
                      busy={bookTrain.isPending}
                      confirmLabel={
                        isBookingThis
                          ? t("book.bookingBusy")
                          : t("book.bookSeats", { count: seatCount })
                      }
                      onConfirm={(nics) => bookTrainFor(run.run_id, nics)}
                      onCancel={() => setPartyRunId(null)}
                    />
                  )}
                </Card>
              );
            })
          )}
        </div>
      </main>
    </CitizenLayout>
  );
}
