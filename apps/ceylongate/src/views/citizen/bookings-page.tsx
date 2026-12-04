import { useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
  useWithdrawAllConsents,
  useWithdrawConsent,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

function BookingQr({ value }: { value: string }) {
  return (
    <QRCodeSVG
      value={value}
      role="img"
      aria-label={`QR code for ${value}`}
      bgColor="transparent"
      fgColor="currentColor"
      className="size-24 shrink-0 border border-foreground bg-background p-1.5 text-foreground"
    />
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
  const parkStatus = useCitizenParkStatus();
  const dataLog = useDataLog();
  const consents = useCitizenConsents();
  const withdrawConsent = useWithdrawConsent();
  const withdrawAll = useWithdrawAllConsents();
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);

  const closures = (parkStatus.data ?? []).filter((block) => block.status === "closed");
  const activeConsents = (consents.data ?? []).filter((consent) => consent.status === "in_use");

  return (
    <CitizenLayout>
      <main className="mx-auto grid w-full max-w-7xl flex-1 content-start gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[1fr_380px]">
        <section className="flex min-w-0 flex-col gap-4">
          <Eyebrow>මගේ වෙන්කිරීම් · Bookings & Permits</Eyebrow>

          {cancelBooking.error && (
            <Alert variant="destructive" lang="en">
              <AlertDescription>{cancelBooking.error.message}</AlertDescription>
            </Alert>
          )}

          {(bookings.data?.length ?? 0) > 0 ? (
            bookings.data?.map((booking) => {
              const cancelled = booking.status === "cancelled";
              const spokenSummary = `${booking.service} reference ${booking.sandbox_ref} on ${booking.service_date} for ${booking.units} people. Status ${booking.status}.`;
              return (
                <Card key={booking.id}>
                  <CardContent className="flex flex-wrap gap-6">
                    <BookingQr value={`CG:${booking.service}:${booking.sandbox_ref}`} />
                    <div className="flex min-w-55 flex-1 flex-col gap-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Eyebrow>
                          {booking.service} · {formatColomboDate(booking.service_date)}
                        </Eyebrow>
                        <Badge variant={cancelled ? "destructive" : "secondary"}>
                          {booking.status}
                        </Badge>
                      </div>
                      <span className="text-base font-semibold text-foreground">
                        {booking.target}
                      </span>
                      <span lang="en">
                        {booking.units} {booking.service === "railways" ? "seats" : "people"} ·{" "}
                        {booking.channel} channel · LKR 0 fee
                      </span>
                      <span className="text-primary">{booking.sandbox_ref}</span>
                      <div lang="en" className="flex flex-wrap gap-2 pt-2">
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => speakDetails(spokenSummary)}
                        >
                          Hear details
                        </Button>
                        <Button type="button" variant="outline" onClick={() => window.print()}>
                          Print
                        </Button>
                        {!cancelled && (
                          <Button
                            type="button"
                            variant="destructive"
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
                  <p key={block.block_id} className="text-destructive">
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
                <div className="flex flex-wrap items-center gap-2 border-b pb-3">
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
                    className="flex flex-col gap-1 border-b pb-2 last:border-b-0"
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
