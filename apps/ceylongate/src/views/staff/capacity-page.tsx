import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts";
import { DataSourceBadge } from "@/components/data-source-badge";
import { SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardAction,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { Item, ItemContent, ItemDescription, ItemTitle } from "@/components/ui/item";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useTrains } from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const SUGGESTION_THRESHOLD = 85;

const loadByDay = [62, 58, 66, 79, 91, 83, 55, 52, 60, 64, 76, 88, 80, 57].map((load, index) => ({
  day: `${index + 1} Dec`,
  load,
}));

const chartConfig = {
  load: { label: "Seats taken (%)", color: "var(--chart-1)" },
} satisfies ChartConfig;

type Outcome = "pending" | "approved" | "declined";

export function CapacityPage() {
  const [outcome, setOutcome] = useState<Outcome>("pending");
  const trains = useTrains();

  return (
    <StaffPortal role="supervisor">
      <PageHeader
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

      <SectionCard
        title="Seats taken per day"
        description="08:45 run · all classes · dashed line = 85% suggestion threshold · demo data"
      >
        <ChartContainer config={chartConfig} className="aspect-auto h-60 w-full">
          <BarChart data={loadByDay} margin={{ top: 8, right: 8, left: -16 }}>
            <CartesianGrid vertical={false} />
            <XAxis
              dataKey="day"
              tickLine={false}
              axisLine={false}
              tickFormatter={(value: string) => value.split(" ")[0]}
            />
            <YAxis domain={[0, 100]} tickLine={false} axisLine={false} unit="%" />
            <ChartTooltip content={<ChartTooltipContent />} />
            <ReferenceLine
              y={SUGGESTION_THRESHOLD}
              stroke="var(--destructive)"
              strokeDasharray="4 4"
            />
            <Bar dataKey="load" isAnimationActive={false}>
              {loadByDay.map((entry) => (
                <Cell
                  key={entry.day}
                  fill={
                    entry.load >= SUGGESTION_THRESHOLD ? "var(--destructive)" : "var(--color-load)"
                  }
                />
              ))}
            </Bar>
          </BarChart>
        </ChartContainer>
      </SectionCard>

      <SectionCard
        title="Live seat availability"
        description="From Sri Lanka Railways through the gateway"
        action={<DataSourceBadge live={Boolean(trains.data)} />}
      >
        {trains.data ? (
          <Table className="min-w-150">
            <TableHeader>
              <TableRow>
                <TableHead>Train</TableHead>
                <TableHead>Route</TableHead>
                <TableHead>Departs</TableHead>
                <TableHead>Arrives</TableHead>
                <TableHead className="text-right">Seats free</TableHead>
                <TableHead className="text-right">Fare</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {trains.data.map((train) => (
                <TableRow key={train.train_code}>
                  <TableCell className="text-foreground">
                    {train.train_code} · {train.train_name}
                  </TableCell>
                  <TableCell>
                    {train.origin} → {train.destination}
                  </TableCell>
                  <TableCell>{train.departure_time}</TableCell>
                  <TableCell>{train.arrival_time}</TableCell>
                  <TableCell className="text-right">{train.available_seats}</TableCell>
                  <TableCell className="text-right">
                    LKR {train.fare_lkr.toLocaleString()}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {trains.isPending
              ? "Loading live seats…"
              : "The gateway is not reachable. Start it with make dev-gateway to see live seats."}
          </Note>
        )}
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-[1fr_340px]">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              Add one 2nd class carriage to the 08:45 on Sat 5 Dec
            </CardTitle>
            <CardAction>
              <Badge>Needs your approval</Badge>
            </CardAction>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-relaxed">
              The run is 91% full four days early, and 48 partner requests were refused. One spare
              carriage at Kandy depot adds 60 seats. By the citizen rule, 18 of them are kept for
              citizens and 42 are open to partners.
            </p>
          </CardContent>
          <CardFooter className="gap-2">
            {outcome === "pending" ? (
              <>
                <Button size="lg" onClick={() => setOutcome("approved")}>
                  Approve carriage
                </Button>
                <Button size="lg" variant="outline" onClick={() => setOutcome("declined")}>
                  Decline
                </Button>
              </>
            ) : (
              <p
                role="status"
                className={outcome === "approved" ? "font-semibold text-primary" : "font-semibold"}
              >
                {outcome === "approved"
                  ? "Approved. 60 seats added: 18 for citizens, 42 for partners."
                  : "Declined. The suggestion is closed and recorded."}
              </p>
            )}
          </CardFooter>
        </Card>

        <SectionCard title="Also open">
          <Item variant="muted" size="sm">
            <ItemContent>
              <ItemTitle>Sat 12 Dec · 08:45 · 88% taken</ItemTitle>
              <ItemDescription>
                Suggest: add one carriage · 1 spare left after the one above
              </ItemDescription>
            </ItemContent>
          </Item>
          <Note className="pt-3">
            Suggestions are made from booking numbers. The decision and your name are recorded.
          </Note>
        </SectionCard>
      </div>
    </StaffPortal>
  );
}
