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
import { formatColomboDate } from "@/lib/format";
import {
  useCancelBooking,
  useCitizenBookings,
  useCitizenParkStatus,
  useRequestClosureRefund,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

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

function speakDetails(text: string) {
  if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
}

export function BookingsPage() {
  const bookings = useCitizenBookings();
  const cancelBooking = useCancelBooking();
  const requestRefund = useRequestClosureRefund();
  const parkStatus = useCitizenParkStatus();
  const [refundNotice, setRefundNotice] = useState<string | null>(null);

  const closures = (parkStatus.data ?? []).filter((block) => block.status === "closed");

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow="මගේ වෙන්කිරීම් · Bookings & Permits"
          title="Confirmed tickets and safari permits"
          description="Present your QR code at the station or park gate. All citizen bookings carry zero platform fee."
          action={
            <Link to="/citizen/book" className={buttonVariants({ size: "sm" })}>
              Book trains or safari
            </Link>
          }
        />

        <div className="grid content-start gap-5 lg:grid-cols-[minmax(0,1fr)_360px]">
          <section className="flex min-w-0 flex-col gap-4">
            {(cancelBooking.error ?? requestRefund.error) && (
              <Alert variant="destructive" lang="en">
                <AlertDescription>
                  {(cancelBooking.error ?? requestRefund.error)?.message}
                </AlertDescription>
              </Alert>
            )}

            {refundNotice && (
              <Alert role="status" lang="en">
                <AlertTitle className="text-primary">Closure refund requested</AlertTitle>
                <AlertDescription>{refundNotice}</AlertDescription>
              </Alert>
            )}

            {(bookings.data?.length ?? 0) > 0 ? (
              bookings.data?.map((booking) => {
                const cancelled = booking.status === "cancelled";
                const isWildlife = booking.service === "wildlife";
                const ServiceIcon = isWildlife ? TreesIcon : TrainFrontIcon;
                const spokenSummary = `${booking.service} reference ${booking.sandbox_ref} on ${booking.service_date} for ${booking.units} people. Status ${booking.status}.`;
                return (
                  <Card key={booking.id} className="overflow-hidden py-0">
                    <div className="flex items-center justify-between gap-2 bg-muted/40 px-4.5 py-2.5">
                      <div className="flex items-center gap-2">
                        <ServiceIcon className="size-4 text-primary" aria-hidden="true" />
                        <Eyebrow>
                          {booking.service} · {formatColomboDate(booking.service_date)}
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
                        {booking.status}
                      </Badge>
                    </div>
                    <CardContent className="flex flex-wrap gap-5 py-4.5">
                      <BookingQr value={`CG:${booking.service}:${booking.sandbox_ref}`} />
                      <div className="flex min-w-55 flex-1 flex-col gap-1.5">
                        <span className="text-base font-semibold text-foreground">
                          {booking.target}
                        </span>
                        <span lang="en" className="text-[13px] text-muted-foreground">
                          {booking.units} {booking.service === "railways" ? "seats" : "people"} ·{" "}
                          {booking.channel} channel · LKR 0 fee
                        </span>
                        <span className="font-mono text-sm font-semibold text-primary">
                          {booking.sandbox_ref}
                        </span>
                        <div lang="en" className="flex flex-wrap gap-2 pt-2">
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => speakDetails(spokenSummary)}
                          >
                            Hear details
                          </Button>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            onClick={() => window.print()}
                          >
                            Print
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
                                        `Refund request submitted for permit ${booking.sandbox_ref}. A warden will review it.`,
                                      ),
                                  },
                                );
                              }}
                            >
                              {requestRefund.isPending && requestRefund.variables?.id === booking.id
                                ? "Requesting…"
                                : "Request closure refund"}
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
                              Cancel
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
                  <Note lang="en">
                    {bookings.isPending
                      ? "Loading your bookings…"
                      : bookings.isError
                        ? `Could not load your bookings: ${bookings.error.message}`
                        : "No bookings yet. Book trains or safari permits directly, or ask the assistant."}
                  </Note>
                </CardContent>
              </Card>
            )}
          </section>

          <aside className="flex min-w-0 flex-col gap-4">
            <SectionCard title="යාවත්කාලීන · Park updates">
              {closures.length > 0 ? (
                <div lang="en" className="flex flex-col gap-2">
                  {closures.map((block) => (
                    <p key={block.block_id} className="text-[13px] font-medium text-destructive">
                      {block.name} closed until {block.closed_to ?? "notice"}
                      {block.reason ? ` (${block.reason})` : ""}.
                    </p>
                  ))}
                </div>
              ) : (
                <Note lang="en">
                  {parkStatus.isPending ? "Checking park status…" : "All Yala blocks are open."}
                </Note>
              )}
            </SectionCard>

            <SectionCard title="Privacy, consents & notices">
              <div lang="en" className="flex flex-col gap-3">
                <Note>
                  Review your partner permissions, government data access log, and recent service
                  notifications.
                </Note>
                <Link
                  to="/citizen/privacy"
                  className={buttonVariants({ variant: "outline", size: "sm" })}
                >
                  Open Privacy &amp; Data
                </Link>
              </div>
            </SectionCard>
          </aside>
        </div>
      </main>
    </CitizenLayout>
  );
}
