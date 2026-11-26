import { useState } from "react";
import { StatRow } from "@/components/stat-row";
import { Eyebrow, Note, PageIntro, Tag } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { StaffPortal } from "@/views/staff/staff-portal";

const SUGGESTION_THRESHOLD = 85;

const loadByDay = [62, 58, 66, 79, 91, 83, 55, 52, 60, 64, 76, 88, 80, 57];

type Outcome = "pending" | "approved" | "declined";

function LoadChart() {
  return (
    <section aria-label="Seats taken per day" className="flex flex-col gap-3">
      <div className="flex flex-wrap justify-between gap-2">
        <Eyebrow>Seats taken per day · 08:45 run · all classes</Eyebrow>
        <Note>Line = 85% suggestion threshold · demo data</Note>
      </div>
      <div className="relative h-50 border-b border-border-strong">
        <div
          aria-hidden="true"
          className="absolute inset-x-0 border-t border-dashed border-destructive"
          style={{ bottom: `${SUGGESTION_THRESHOLD}%` }}
        />
        <ol className="grid h-full grid-cols-14 items-end gap-1.5 sm:gap-2.5">
          {loadByDay.map((load, index) => (
            <li
              key={index}
              aria-label={`${index + 1} Dec: ${load}% taken`}
              className={cn(
                "w-full",
                load >= SUGGESTION_THRESHOLD ? "bg-destructive" : "bg-chart-partner",
              )}
              style={{ height: `${load}%` }}
            />
          ))}
        </ol>
      </div>
      <div aria-hidden="true" className="grid grid-cols-14 gap-1.5 font-mono text-xs sm:gap-2.5">
        {loadByDay.map((load, index) => (
          <span
            key={index}
            className={cn(
              "text-center",
              load >= SUGGESTION_THRESHOLD ? "text-destructive" : "text-muted-foreground",
            )}
          >
            {index + 1}
          </span>
        ))}
      </div>
    </section>
  );
}

export function CapacityPage() {
  const [outcome, setOutcome] = useState<Outcome>("pending");

  return (
    <StaffPortal role="supervisor">
      <PageIntro
        eyebrow="Sri Lanka Railways · Kandy → Ella · next 14 days"
        title="Saturday 5 December is almost full"
        description="Demand comes from partner and citizen bookings combined. Names are never shown here."
      />

      <StatRow
        stats={[
          { value: "91%", label: "Seats taken on the 08:45, Sat 5 Dec", tone: "problem" },
          { value: "48", label: "Partner requests refused for that run" },
          { value: "22", label: "Citizen seats still free (protected)" },
          { value: outcome === "approved" ? "1" : "2", label: "Spare carriages at Kandy depot" },
        ]}
      />

      <LoadChart />

      <section aria-label="Suggestion" className="flex flex-wrap gap-10 border-t pt-6">
        <div className="flex min-w-0 flex-[3_1_420px] flex-col gap-3">
          <Tag>Suggestion · needs your approval</Tag>
          <h2 className="font-heading text-[22px] font-semibold tracking-tight">
            Add one 2nd class carriage to the 08:45 on Sat 5 Dec
          </h2>
          <p className="text-base leading-relaxed">
            The run is 91% full four days early, and 48 partner requests were refused. One spare
            carriage at Kandy depot adds 60 seats. By the citizen rule, 18 of them are kept for
            citizens and 42 are open to partners.
          </p>
          {outcome === "pending" ? (
            <div className="flex flex-wrap gap-2.5 pt-1.5">
              <Button onClick={() => setOutcome("approved")}>Approve carriage</Button>
              <Button variant="outline" onClick={() => setOutcome("declined")}>
                Decline
              </Button>
            </div>
          ) : (
            <p
              role="status"
              className={cn(
                "pt-1.5 text-[15px] font-semibold",
                outcome === "approved" ? "text-primary" : "text-foreground",
              )}
            >
              {outcome === "approved"
                ? "Approved. 60 seats added: 18 for citizens, 42 for partners."
                : "Declined. The suggestion is closed and recorded."}
            </p>
          )}
        </div>
        <div className="flex min-w-0 flex-[2_1_280px] flex-col gap-2.5">
          <Eyebrow className="border-b pb-2.5">Also open</Eyebrow>
          <div className="flex flex-col gap-0.5 border-b pb-3">
            <span className="text-foreground">Sat 12 Dec · 08:45 · 88% taken</span>
            <span className="text-[13px] text-muted-foreground">
              Suggest: add one carriage · 1 spare left after the one above
            </span>
          </div>
          <Note>
            Suggestions are made from booking numbers. The decision and your name are recorded.
          </Note>
        </div>
      </section>
    </StaffPortal>
  );
}
