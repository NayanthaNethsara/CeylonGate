import { Bar, BarChart, CartesianGrid, Cell, ReferenceLine, XAxis, YAxis } from "recharts";
import { DataSourceBadge } from "@/components/data-source-badge";
import { SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemTitle,
} from "@/components/ui/item";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatColomboDate } from "@/lib/format";
import { useDecideSuggestion, useLoad, useScan, useSuggestions } from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const chartConfig = {
  load: { label: "Seats taken (%)", color: "var(--chart-1)" },
} satisfies ChartConfig;

export function CapacityPage() {
  const load = useLoad();
  const suggestions = useSuggestions();
  const decideSuggestion = useDecideSuggestion();
  const scan = useScan();

  const points = load.data?.points ?? [];
  const thresholdPct = Math.round((load.data?.threshold ?? 0.85) * 100);
  const chartData = points.map((point) => ({
    day: formatColomboDate(point.date),
    load: Math.round(point.load_factor * 100),
    run_id: point.run_id,
  }));

  const peakLoad = chartData.reduce((max, item) => Math.max(max, item.load), 0);
  const aboveThreshold = chartData.filter((item) => item.load >= thresholdPct).length;
  const openSuggestions = (suggestions.data ?? []).filter((item) => item.status === "open");
  const primary = openSuggestions[0] ?? null;
  const others = openSuggestions.slice(1);

  return (
    <StaffPortal>
      <PageHeader
        eyebrow="Sri Lanka Railways · Kandy → Ella · next 14 days"
        title={
          openSuggestions.length > 0
            ? `${openSuggestions.length} capacity ${openSuggestions.length === 1 ? "suggestion" : "suggestions"} ready for review`
            : "Demand across Kandy → Ella runs"
        }
        description="Demand comes from partner and citizen bookings combined. Names are never shown here."
        action={
          <div className="flex items-center gap-2">
            <DataSourceBadge live={Boolean(load.data)} />
            <Button
              type="button"
              variant="outline"
              disabled={scan.isPending}
              onClick={() => scan.mutate()}
            >
              {scan.isPending ? "Scanning…" : "Scan demand"}
            </Button>
          </div>
        }
      />

      <StatRow
        stats={[
          {
            value: `${peakLoad}%`,
            label: "Peak load in next 14 days",
            tone: peakLoad >= thresholdPct ? "problem" : "default",
          },
          { value: String(aboveThreshold), label: `Runs at or above ${thresholdPct}%` },
          { value: String(openSuggestions.length), label: "Open carriage suggestions" },
          {
            value: String(load.data?.spare_carriages ?? 0),
            label: "Spare carriages at Kandy depot",
          },
        ]}
      />

      <SectionCard
        title="Seats taken per day"
        description={`1005 Podi Menike · 2nd class · dashed line = ${thresholdPct}% suggestion threshold`}
        action={<DataSourceBadge live={Boolean(load.data)} />}
      >
        {chartData.length > 0 ? (
          <ChartContainer config={chartConfig} className="aspect-auto h-60 w-full">
            <BarChart data={chartData} margin={{ top: 8, right: 8, left: -16 }}>
              <CartesianGrid vertical={false} />
              <XAxis dataKey="day" tickLine={false} axisLine={false} />
              <YAxis domain={[0, 100]} tickLine={false} axisLine={false} unit="%" />
              <ChartTooltip content={<ChartTooltipContent />} />
              <ReferenceLine y={thresholdPct} stroke="var(--destructive)" strokeDasharray="4 4" />
              <Bar dataKey="load" isAnimationActive={false}>
                {chartData.map((entry) => (
                  <Cell
                    key={entry.run_id}
                    fill={entry.load >= thresholdPct ? "var(--destructive)" : "var(--color-load)"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ChartContainer>
        ) : (
          <Note>{load.isPending ? "Loading 14-day demand…" : "Load forecast unavailable."}</Note>
        )}
      </SectionCard>

      <SectionCard
        title="Live seat availability"
        description="From Sri Lanka Railways through the gateway"
        action={<DataSourceBadge live={Boolean(load.data)} />}
      >
        {points.length > 0 ? (
          <Table className="min-w-150">
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>Run ID</TableHead>
                <TableHead className="text-right">Load</TableHead>
                <TableHead className="text-right">Partner seats free</TableHead>
                <TableHead className="text-right">Citizen seats free</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {points.map((point) => {
                const loadPct = Math.round(point.load_factor * 100);
                return (
                  <TableRow key={point.run_id}>
                    <TableCell className="text-foreground">
                      {formatColomboDate(point.date)}
                    </TableCell>
                    <TableCell>{point.run_id}</TableCell>
                    <TableCell
                      className={
                        loadPct >= thresholdPct
                          ? "text-right font-semibold text-destructive"
                          : "text-right"
                      }
                    >
                      {loadPct}%
                    </TableCell>
                    <TableCell className="text-right">{point.available_partner}</TableCell>
                    <TableCell className="text-right">{point.available_citizen}</TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        ) : (
          <Note>{load.isPending ? "Loading live seats…" : "No runs returned."}</Note>
        )}
      </SectionCard>

      <div className="grid gap-4 lg:grid-cols-[1fr_360px]">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {primary
                ? `Add one ${primary.evidence.class} class carriage to ${primary.evidence.train} (${primary.evidence.date})`
                : "No open carriage suggestions"}
            </CardTitle>
            {primary && (
              <CardAction>
                <Badge>Needs your approval</Badge>
              </CardAction>
            )}
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {decideSuggestion.error && (
              <Alert variant="destructive">
                <AlertDescription>{decideSuggestion.error.message}</AlertDescription>
              </Alert>
            )}
            {primary ? (
              <>
                <p className="text-sm leading-relaxed">{primary.ai_text}</p>
                <Note>
                  {primary.evidence.depart_time.slice(0, 5)} · {primary.evidence.carriage_seats}{" "}
                  seats added ({primary.evidence.seats_for_citizens} for citizens,{" "}
                  {primary.evidence.seats_for_partners} for partners)
                </Note>
              </>
            ) : (
              <Note>
                All runs are within capacity or suggestions have been decided. Use Scan demand to
                check again.
              </Note>
            )}
          </CardContent>
          {primary && (
            <CardFooter className="gap-2">
              <Button
                type="button"
                size="lg"
                disabled={decideSuggestion.isPending}
                onClick={() => decideSuggestion.mutate({ id: primary.id, decision: "approve" })}
              >
                Approve carriage
              </Button>
              <Button
                type="button"
                size="lg"
                variant="outline"
                disabled={decideSuggestion.isPending}
                onClick={() => decideSuggestion.mutate({ id: primary.id, decision: "decline" })}
              >
                Decline
              </Button>
            </CardFooter>
          )}
        </Card>

        <SectionCard title="Other suggestions">
          {others.length > 0 ? (
            <ItemGroup className="gap-2">
              {others.map((item) => (
                <Item key={item.id} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>
                      {item.evidence.date} · {Math.round(item.evidence.load_factor * 100)}% taken
                    </ItemTitle>
                    <ItemDescription>{item.target}</ItemDescription>
                  </ItemContent>
                  <ItemActions>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      disabled={decideSuggestion.isPending}
                      onClick={() => decideSuggestion.mutate({ id: item.id, decision: "approve" })}
                    >
                      Approve
                    </Button>
                  </ItemActions>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>
              Suggestions are made from booking numbers. The decision and your name are recorded.
            </Note>
          )}
        </SectionCard>
      </div>
    </StaffPortal>
  );
}
