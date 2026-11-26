import { CheckIcon } from "lucide-react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const bookings = [
  {
    kind: "Train · Sat 5 Dec",
    title: "මහනුවර 08:45 → ඇල්ල 15:10",
    detail: "2nd class · 4 seats · coach C, seats 21–24",
    reference: "PNR KE-2051-8834",
  },
  {
    kind: "Yala · Sun 6 Dec",
    title: "5 කලාපය · උදෑසන · 4 දෙනා",
    detail: "Gate opens 06:00 · bring this code and your NIC",
    reference: "Permit YL-B5-30172",
  },
];

function QrPlaceholder() {
  return (
    <div
      role="img"
      aria-label="QR code placeholder"
      className="flex size-28 shrink-0 items-center justify-center border border-foreground text-[10px] text-muted-foreground"
    >
      QR CODE
    </div>
  );
}

export function BookingsPage() {
  return (
    <CitizenLayout>
      <main className="mx-auto grid w-full max-w-7xl flex-1 content-start gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[1fr_380px]">
        <section className="flex min-w-0 flex-col gap-4">
          <Alert>
            <CheckIcon aria-hidden="true" />
            <AlertTitle className="text-base">වෙන්කිරීම සාර්ථකයි</AlertTitle>
            <AlertDescription lang="en">
              Your train seats and safari permit are booked. No fee.
            </AlertDescription>
          </Alert>

          <Eyebrow>ඉදිරි ගමන් · Upcoming</Eyebrow>

          {bookings.map((booking) => (
            <Card key={booking.reference}>
              <CardContent className="flex flex-wrap gap-6">
                <QrPlaceholder />
                <div className="flex min-w-55 flex-1 flex-col gap-1.5">
                  <Eyebrow>{booking.kind}</Eyebrow>
                  <span className="text-base font-semibold text-foreground">{booking.title}</span>
                  <span lang="en">{booking.detail}</span>
                  <span className="text-primary">{booking.reference}</span>
                  <div lang="en" className="flex flex-wrap gap-2 pt-2">
                    <Button variant="outline">Hear details</Button>
                    <Button variant="outline" onClick={() => window.print()}>
                      Print
                    </Button>
                    <Button variant="destructive">Cancel</Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </section>

        <aside className="flex min-w-0 flex-col gap-4">
          <SectionCard title="යාවත්කාලීන · Updates">
            <p className="text-foreground">
              යාල 1 කලාපය 4–6 දෙසැම්බර් වසා ඇත. ඔබේ සැලැස්මේ 5 කලාපය නිසා වෙනසක් නැහැ.
            </p>
            <Note lang="en" className="pt-1">
              Block 1 closed. No change for you. · Wildlife Dept · 2 Dec
            </Note>
            <Note lang="en" className="pt-3">
              You also get these by SMS in Sinhala.
            </Note>
          </SectionCard>

          <SectionCard title="ඔබේ දත්ත · Who used your data">
            <div lang="en">
              <KeyValueList
                items={[
                  { label: "Railways · booked 4 seats for you", value: "2 Dec 14:20" },
                  { label: "Wildlife · issued your permit", value: "2 Dec 14:20" },
                  { label: "Businesses with your consent", value: "None" },
                ]}
              />
              <a href="#consents">Manage consents and download your records</a>
            </div>
          </SectionCard>
        </aside>
      </main>
    </CitizenLayout>
  );
}
