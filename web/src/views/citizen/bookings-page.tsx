import { CheckIcon } from "lucide-react";
import { Eyebrow, Row } from "@/components/typography";
import { Button } from "@/components/ui/button";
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

const dataLog = [
  { what: "Railways · booked 4 seats for you", when: "2 Dec 14:20" },
  { what: "Wildlife · issued your permit", when: "2 Dec 14:20" },
];

function QrPlaceholder() {
  return (
    <div
      role="img"
      aria-label="QR code placeholder"
      className="flex size-30 shrink-0 items-center justify-center border border-foreground font-mono text-[11px] text-muted-foreground"
    >
      QR CODE
    </div>
  );
}

export function BookingsPage() {
  return (
    <CitizenLayout>
      <main className="mx-auto flex w-full max-w-[1440px] flex-1 flex-wrap gap-12 px-4 pt-8 pb-12 sm:px-12">
        <section className="flex min-w-0 flex-[3_1_560px] flex-col gap-7">
          <div className="flex items-center gap-3.5 border-b pb-5">
            <CheckIcon
              className="size-9 shrink-0 text-primary"
              strokeWidth={1.6}
              aria-hidden="true"
            />
            <div className="flex flex-col gap-0.5">
              <h1 className="text-[28px] font-semibold">වෙන්කිරීම සාර්ථකයි</h1>
              <span lang="en" className="text-[15px]">
                Your train seats and safari permit are booked. No fee.
              </span>
            </div>
          </div>

          <Eyebrow>ඉදිරි ගමන් · Upcoming</Eyebrow>

          {bookings.map((booking) => (
            <article key={booking.reference} className="flex flex-wrap gap-7 border-b pb-6">
              <QrPlaceholder />
              <div className="flex min-w-[240px] flex-1 flex-col gap-1.5">
                <Eyebrow>{booking.kind}</Eyebrow>
                <span className="text-xl font-semibold text-foreground">{booking.title}</span>
                <span lang="en" className="text-[15px]">
                  {booking.detail}
                </span>
                <span className="font-mono text-sm text-primary">{booking.reference}</span>
                <div lang="en" className="flex flex-wrap gap-2 pt-1.5">
                  <Button variant="outline" size="sm">
                    Hear details
                  </Button>
                  <Button variant="outline" size="sm" onClick={() => window.print()}>
                    Print
                  </Button>
                  <Button variant="destructive" size="sm">
                    Cancel
                  </Button>
                </div>
              </div>
            </article>
          ))}
        </section>

        <aside className="flex min-w-0 flex-[2_1_340px] flex-col gap-9">
          <section aria-label="Updates" className="flex flex-col">
            <Eyebrow className="border-b pb-2.5">යාවත්කාලීන · Updates</Eyebrow>
            <div className="flex flex-col gap-1 border-b py-3.5">
              <span className="text-[15px] text-foreground">
                යාල 1 කලාපය 4–6 දෙසැම්බර් වසා ඇත. ඔබේ සැලැස්මේ 5 කලාපය නිසා වෙනසක් නැහැ.
              </span>
              <span lang="en" className="text-[13px] text-muted-foreground">
                Block 1 closed. No change for you. · Wildlife Dept · 2 Dec
              </span>
            </div>
            <span lang="en" className="pt-2.5 text-[13px] text-muted-foreground">
              You also get these by SMS in Sinhala.
            </span>
          </section>

          <section aria-label="Your data" lang="en" className="flex flex-col text-sm">
            <Eyebrow className="border-b pb-2.5">
              <span lang="si">ඔබේ දත්ත</span> · Who used your data
            </Eyebrow>
            {dataLog.map((entry) => (
              <Row key={entry.what}>
                <span>{entry.what}</span>
                <span className="text-muted-foreground">{entry.when}</span>
              </Row>
            ))}
            <Row>
              <span>Businesses with your consent</span>
              <span className="text-foreground">None</span>
            </Row>
            <a href="#consents" className="pt-2.5">
              Manage consents and download your records
            </a>
          </section>
        </aside>
      </main>
    </CitizenLayout>
  );
}
