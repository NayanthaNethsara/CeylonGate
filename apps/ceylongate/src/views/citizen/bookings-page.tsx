import { useState } from "react";
import { TrainFrontIcon, TreesIcon } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { formatColomboDate, formatColomboDateTime } from "@/lib/format";
import {
  useCancelBooking,
  useCitizenBookings,
  useCitizenConsents,
  useCitizenParkStatus,
  useDataLog,
  useRequestClosureRefund,
  useWithdrawAllConsents,
  useWithdrawConsent,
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
  const dataLog = useDataLog();
  const consents = useCitizenConsents();
  const withdrawConsent = useWithdrawConsent();
  const withdrawAll = useWithdrawAllConsents();
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);
  const [refundNotice, setRefundNotice] = useState<string | null>(null);

  const closures = (parkStatus.data ?? []).filter((block) => block.status === "closed");
  const activeConsents = (consents.data ?? []).filter((consent) => consent.status === "in_use");

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto grid w-full max-w-screen-2xl flex-1 content-start gap-5 px-4 py-4 sm:px-6 lg:grid-cols-[minmax(0,1fr)_380px] lg:px-8"
      >
        <section className="flex min-w-0 flex-col gap-4">
          <Eyebrow>මගේ වෙන්කිරීම් · Bookings &amp; Permits</Eyebrow>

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
                      : "No bookings yet. Ask the assistant to find trains or safari slots."}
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

          <SectionCard title="ඔබේ දත්ත · Who used your data">
            <div lang="en">
              {(dataLog.data?.length ?? 0) > 0 ? (
                <KeyValueList
                  items={
                    dataLog.data?.map((entry) => ({
                      label: `${entry.what} (${entry.outcome})`,
                      value: formatColomboDateTime(entry.ts),
                    })) ?? []
                  }
                />
              ) : (
                <Note>
                  {dataLog.isPending ? "Loading data access log…" : "No recorded actions yet."}
                </Note>
              )}
            </div>
          </SectionCard>

          <SectionCard title="Partner consents">
            <div id="consents" lang="en" className="flex flex-col gap-3">
              {(withdrawConsent.error ?? withdrawAll.error) && (
                <Alert variant="destructive">
                  <AlertDescription>
                    {(withdrawConsent.error ?? withdrawAll.error)?.message}
                  </AlertDescription>
                </Alert>
              )}
              {activeConsents.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 border-b border-border/60 pb-3">
                  {confirmRevokeAll ? (
                    <>
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        disabled={withdrawAll.isPending}
                        onClick={() =>
                          withdrawAll.mutate(undefined, {
                            onSuccess: () => setConfirmRevokeAll(false),
                          })
                        }
                      >
                        {withdrawAll.isPending
                          ? "Revoking…"
                          : `Confirm revoke all (${activeConsents.length})`}
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        disabled={withdrawAll.isPending}
                        onClick={() => setConfirmRevokeAll(false)}
                      >
                        Cancel
                      </Button>
                    </>
                  ) : (
                    <Button
                      type="button"
                      variant="destructive"
                      size="sm"
                      onClick={() => setConfirmRevokeAll(true)}
                    >
                      Revoke all access
                    </Button>
                  )}
                </div>
              )}
              {(consents.data?.length ?? 0) > 0 ? (
                consents.data?.map((consent) => (
                  <div
                    key={consent.id}
                    className="flex flex-col gap-1.5 border-b border-border/60 pb-2.5 last:border-b-0 last:pb-0"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-foreground">{consent.partner_name}</span>
                      <Badge variant={consent.status === "in_use" ? "secondary" : "outline"}>
                        {consent.status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                    <span className="text-xs text-muted-foreground">
                      {consent.items.join(" · ")}
                    </span>
                    {consent.status === "in_use" && (
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        className="mt-1 self-start"
                        disabled={withdrawConsent.isPending}
                        onClick={() => withdrawConsent.mutate({ id: consent.id })}
                      >
                        Withdraw consent
                      </Button>
                    )}
                  </div>
                ))
              ) : (
                <Note>
                  {consents.isPending
                    ? "Loading partner consents…"
                    : "You have not granted consent to any business."}
                </Note>
              )}
            </div>
          </SectionCard>
        </aside>
      </main>
    </CitizenLayout>
  );
}
