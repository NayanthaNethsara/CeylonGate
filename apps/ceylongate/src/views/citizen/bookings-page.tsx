import { useState } from "react";
import { Link } from "react-router";
import { TrainFrontIcon, TreesIcon } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { SectionCard } from "@/components/section-card";
import { Eyebrow, Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { type Booking } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { LOCALE_META } from "@/lib/i18n/types";
import {
  useCancelBooking,
  useCitizenBookings,
  useCitizenParkStatus,
  useRequestClosureRefund,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";
import { ModifyBookingSheet } from "@/views/citizen/modify-booking-sheet";
import { RequestsCard } from "@/views/citizen/requests-card";

function BookingQr({ value }: { value: string }) {
  return (
    <div className="shrink-0 self-start border bg-white p-2 text-black">
      <QRCodeSVG
        value={value}
        role="img"
        aria-label={`QR code for ${value}`}
        bgColor="transparent"
        fgColor="currentColor"
        className="size-24"
      />
    </div>
  );
}

function speakDetails(text: string, speechLang: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = speechLang;
  window.speechSynthesis.speak(utterance);
}

export function BookingsPage() {
  const { locale, t, formatDate, formatStatus, localizeApiError } = useI18n();
  const bookings = useCitizenBookings();
  const cancelBooking = useCancelBooking();
  const requestRefund = useRequestClosureRefund();
  const parkStatus = useCitizenParkStatus();
  const [refundNotice, setRefundNotice] = useState<string | null>(null);
  const [modifyingBooking, setModifyingBooking] = useState<Booking | null>(null);
  const [modifyNotice, setModifyNotice] = useState<{
    kind: "rebooked" | "rescheduled";
    message: string;
  } | null>(null);

  const closures = (parkStatus.data ?? []).filter((block) => block.status === "closed");

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow={t("bookings.eyebrow")}
          title={t("bookings.title")}
          description={t("bookings.description")}
          action={
            <Link to="/citizen/services" className={buttonVariants({ size: "sm" })}>
              {t("bookings.bookCta")}
            </Link>
          }
        />

        <div className="grid content-start gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
          <section className="flex min-w-0 flex-col gap-4">
            {(cancelBooking.error ?? requestRefund.error) && (
              <Alert variant="destructive" role="alert">
                <AlertDescription>
                  {localizeApiError(cancelBooking.error ?? requestRefund.error)}
                </AlertDescription>
              </Alert>
            )}

            {refundNotice && (
              <Alert role="status">
                <AlertTitle className="text-primary">{t("bookings.refundTitle")}</AlertTitle>
                <AlertDescription>{refundNotice}</AlertDescription>
              </Alert>
            )}

            {modifyNotice && (
              <Alert role="status">
                <AlertTitle className="text-primary">
                  {modifyNotice.kind === "rebooked"
                    ? t("bookings.rebookedTitle")
                    : t("bookings.rescheduledTitle")}
                </AlertTitle>
                <AlertDescription>{modifyNotice.message}</AlertDescription>
              </Alert>
            )}

            {(bookings.data?.length ?? 0) > 0 ? (
              bookings.data?.map((booking) => {
                const cancelled = booking.status === "cancelled";
                const isWildlife = booking.service === "wildlife";
                const ServiceIcon = isWildlife ? TreesIcon : TrainFrontIcon;
                const serviceLabel = formatStatus(booking.service);
                const statusLabel = formatStatus(booking.status);
                const channelLabel =
                  booking.channel === "citizen"
                    ? t("common.citizenChannel")
                    : t("common.partnerChannel");
                const spokenSummary = t("bookings.spokenSummary", {
                  service: serviceLabel,
                  ref: booking.sandbox_ref,
                  date: formatDate(booking.service_date),
                  units: booking.units,
                  status: statusLabel,
                });
                return (
                  <Card key={booking.id} className="overflow-hidden py-0">
                    <div className="flex items-center justify-between gap-2 bg-muted/40 px-4.5 py-2.5">
                      <div className="flex items-center gap-2">
                        <ServiceIcon className="size-4 text-primary" aria-hidden="true" />
                        <Eyebrow>
                          {serviceLabel} · {formatDate(booking.service_date)}
                        </Eyebrow>
                      </div>
                      <Badge variant={cancelled ? "destructive" : "secondary"}>
                        <span
                          aria-hidden="true"
                          className={
                            cancelled
                              ? "size-1.5 rounded-full bg-destructive"
                              : "size-1.5 rounded-full bg-success"
                          }
                        />
                        {statusLabel}
                      </Badge>
                    </div>
                    <CardContent className="flex flex-wrap gap-5 py-4.5">
                      <BookingQr value={`CG:${booking.service}:${booking.sandbox_ref}`} />
                      <div className="flex min-w-55 flex-1 flex-col gap-1.5">
                        <span className="text-base font-semibold text-foreground">
                          {booking.target}
                        </span>
                        <span className="text-[13px] text-muted-foreground">
                          {booking.units}{" "}
                          {booking.service === "railways"
                            ? t("bookings.seatsUnit")
                            : t("bookings.peopleUnit")}{" "}
                          · {channelLabel} · {t("common.lkrZeroFee")}
                        </span>
                        <span className="font-mono text-sm font-semibold text-primary">
                          {booking.sandbox_ref}
                        </span>
                        <div className="flex flex-wrap gap-2 pt-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() =>
                              speakDetails(spokenSummary, LOCALE_META[locale].speechLang)
                            }
                          >
                            {t("bookings.hearDetails")}
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => window.print()}
                          >
                            {t("common.print")}
                          </Button>
                          {!cancelled && isWildlife && closures.length > 0 && (
                            <Button
                              type="button"
                              variant="secondary"
                              size="sm"
                              disabled={requestRefund.isPending}
                              onClick={() => {
                                setRefundNotice(null);
                                requestRefund.mutate(
                                  { id: booking.id },
                                  {
                                    onSuccess: () =>
                                      setRefundNotice(
                                        t("bookings.refundNotice", { ref: booking.sandbox_ref }),
                                      ),
                                  },
                                );
                              }}
                            >
                              {requestRefund.isPending && requestRefund.variables?.id === booking.id
                                ? t("bookings.requestingRefund")
                                : t("bookings.requestRefund")}
                            </Button>
                          )}
                          {!cancelled && (
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              onClick={() => {
                                setModifyNotice(null);
                                setModifyingBooking(booking);
                              }}
                            >
                              {isWildlife ? t("bookings.reschedule") : t("bookings.rebook")}
                            </Button>
                          )}
                          {!cancelled && (
                            <Button
                              type="button"
                              variant="destructive"
                              size="sm"
                              disabled={cancelBooking.isPending}
                              onClick={() => cancelBooking.mutate({ id: booking.id })}
                            >
                              {t("common.cancel")}
                            </Button>
                          )}
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                );
              })
            ) : (
              <Card>
                <CardContent className="py-8">
                  <Note>
                    {bookings.isPending
                      ? t("bookings.loading")
                      : bookings.isError
                        ? t("bookings.loadError", {
                            message: localizeApiError(bookings.error),
                          })
                        : t("bookings.empty")}
                  </Note>
                </CardContent>
              </Card>
            )}
          </section>

          <aside className="flex min-w-0 flex-col gap-4">
            <RequestsCard />

            <SectionCard title={t("bookings.parkUpdatesTitle")}>
              {closures.length > 0 ? (
                <div className="flex flex-col gap-2">
                  {closures.map((block) => (
                    <p key={block.block_id} className="text-[13px] font-medium text-destructive">
                      {t("bookings.closedUntil", {
                        name: block.name,
                        until: block.closed_to ?? t("common.notice"),
                        reason: block.reason ? ` (${block.reason})` : "",
                      })}
                    </p>
                  ))}
                </div>
              ) : (
                <Note>
                  {parkStatus.isPending ? t("bookings.checkingPark") : t("bookings.allOpen")}
                </Note>
              )}
            </SectionCard>

            <SectionCard title={t("bookings.privacyCardTitle")}>
              <div className="flex flex-col gap-3">
                <Note>{t("bookings.privacyCardBody")}</Note>
                <Link
                  to="/citizen/privacy"
                  className={buttonVariants({ variant: "outline", size: "sm" })}
                >
                  {t("bookings.openPrivacy")}
                </Link>
              </div>
            </SectionCard>
          </aside>
        </div>
      </main>
      <ModifyBookingSheet
        booking={modifyingBooking}
        onOpenChange={(open) => {
          if (!open) setModifyingBooking(null);
        }}
        onCompleted={(kind, ref, target) =>
          setModifyNotice({
            kind,
            message:
              kind === "rebooked"
                ? t("bookings.rebookedNotice", { ref, target })
                : t("bookings.rescheduledNotice", { ref, target }),
          })
        }
      />
    </CitizenLayout>
  );
}
