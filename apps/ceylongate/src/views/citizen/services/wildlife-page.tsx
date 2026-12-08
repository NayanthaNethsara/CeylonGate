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
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { type CitizenManualBookResult } from "@/lib/api";
import { colomboDateInput } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { useBookCitizenSafari, useCitizenParks, useSearchCitizenSlots } from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";
import { TravelPartyStep } from "@/views/citizen/services/travel-party-step";
import { WildlifeGroupSection } from "@/views/citizen/services/wildlife-group-section";

export function WildlifeServicePage() {
  const { t, formatDate, formatCurrency, formatStatus, localizeApiError } = useI18n();
  const defaultDate = colomboDateInput(1);
  const parks = useCitizenParks();

  const [parkDraft, setParkDraft] = useState("yala");
  const [dateDraft, setDateDraft] = useState(defaultDate);
  const [paxDraft, setPaxDraft] = useState("1");
  const [query, setQuery] = useState({
    park: "yala",
    date: defaultDate,
    pax: 1,
  });

  const [partySlotId, setPartySlotId] = useState<string | null>(null);
  const [lastBooking, setLastBooking] = useState<CitizenManualBookResult | null>(null);

  const slots = useSearchCitizenSlots(query);
  const bookSafari = useBookCitizenSafari();

  const parkItems = (parks.data ?? []).map((park) => ({
    value: park.park_id,
    label: `${park.name} (${park.district})`,
  }));
  const fallbackParkItems =
    parkItems.length > 0 ? parkItems : [{ value: "yala", label: "Yala National Park" }];
  const selectedPark = (parks.data ?? []).find((park) => park.park_id === query.park);

  const partySizeOptions = [1, 2, 3, 4, 5, 6].map((n) => ({
    value: String(n),
    label: t(n === 1 ? "book.personSingular" : "book.personPlural", { count: n }),
  }));

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    setQuery({
      park: parkDraft,
      date: dateDraft,
      pax: Math.max(1, Number(paxDraft) || 1),
    });
  }

  function bookSafariFor(slotId: string, companionNics: string[]) {
    setLastBooking(null);
    bookSafari.mutate(
      { slot_id: slotId, people: query.pax, companion_nics: companionNics },
      {
        onSuccess: (result) => {
          setPartySlotId(null);
          setLastBooking(result);
        },
      },
    );
  }

  // One person books straight away; more people first ask who is going.
  function handleBookSafari(slotId: string) {
    if (query.pax > 1) setPartySlotId(slotId);
    else bookSafariFor(slotId, []);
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
          eyebrow={t("services.wildlife.department")}
          title={t("services.wildlife.title")}
          description={t("services.wildlife.description")}
        />

        <Tabs defaultValue="single" className="gap-5">
          <TabsList>
            <TabsTrigger value="single">{t("wildlife.tabSingle")}</TabsTrigger>
            <TabsTrigger value="group">{t("wildlife.tabGroup")}</TabsTrigger>
          </TabsList>

          <TabsContent value="single" className="flex flex-col gap-5">
            {bookSafari.error && (
              <Alert variant="destructive" role="alert">
                <AlertTitle>{t("book.errorTitle")}</AlertTitle>
                <AlertDescription>{localizeApiError(bookSafari.error)}</AlertDescription>
              </Alert>
            )}

            {lastBooking && (
              <Alert role="status">
                <AlertTitle className="font-mono text-primary">
                  {t("book.confirmedTitle", {
                    ref: lastBooking.permit_no ?? lastBooking.booking_id,
                  })}
                </AlertTitle>
                <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
                  <span>{t("book.confirmedSafari", { count: lastBooking.pax ?? 1 })}</span>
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
              <CardContent className="flex flex-col gap-4 pt-5">
                <search>
                  <form
                    onSubmit={submitSearch}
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
                        value={dateDraft}
                        onChange={(event) => setDateDraft(event.target.value)}
                      />
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="safari-pax">{t("book.visitorsLabel")}</Label>
                      <Select
                        items={partySizeOptions}
                        value={paxDraft}
                        onValueChange={(next) => next && setPaxDraft(next)}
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
                  const peopleCount = query.pax;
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
                          disabled={
                            isClosed ||
                            slot.available_for_you < 1 ||
                            bookSafari.isPending ||
                            partySlotId === slot.slot_id
                          }
                          onClick={() => handleBookSafari(slot.slot_id)}
                        >
                          {isBookingThis
                            ? t("book.issuing")
                            : isClosed
                              ? formatStatus("closed")
                              : t("book.bookPermit", { count: peopleCount })}
                        </Button>
                      </CardContent>
                      {partySlotId === slot.slot_id && (
                        <TravelPartyStep
                          seats={peopleCount}
                          busy={bookSafari.isPending}
                          confirmLabel={
                            isBookingThis
                              ? t("book.issuing")
                              : t("book.bookPermit", { count: peopleCount })
                          }
                          onConfirm={(nics) => bookSafariFor(slot.slot_id, nics)}
                          onCancel={() => setPartySlotId(null)}
                        />
                      )}
                    </Card>
                  );
                })
              )}
            </div>
          </TabsContent>

          <TabsContent value="group">
            <WildlifeGroupSection />
          </TabsContent>
        </Tabs>
      </main>
    </CitizenLayout>
  );
}
