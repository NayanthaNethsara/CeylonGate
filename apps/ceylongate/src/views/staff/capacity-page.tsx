import { useState } from "react";
import { StatRow } from "@/components/stat-row";
import { PageHeader } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  useLoad,
  useRailwaysSummary,
  useScan,
  useSuggestions,
  useSupervisorTrains,
} from "@/lib/queries";
import { BookingsSection } from "@/views/staff/railways/bookings-section";
import { DemandSection } from "@/views/staff/railways/demand-section";
import { FleetSection } from "@/views/staff/railways/fleet-section";
import { StaffPortal } from "@/views/staff/staff-portal";

export function CapacityPage() {
  const [tab, setTab] = useState("demand");
  const [trainNo, setTrainNo] = useState("1005");
  const [travelClass, setTravelClass] = useState("second");

  const load = useLoad(trainNo, travelClass);
  const summary = useRailwaysSummary();
  const fleet = useSupervisorTrains();
  const suggestions = useSuggestions();
  const scan = useScan();

  const trains = load.data?.trains ?? [];
  const selectedTrain = trains.find((item) => item.train_no === trainNo);
  const routeLabel = selectedTrain
    ? `${selectedTrain.origin} → ${selectedTrain.destination}`
    : "Kandy → Ella";
  const points = load.data?.points ?? [];
  const threshold = load.data?.threshold ?? 0.85;
  const thresholdPct = Math.round(threshold * 100);
  const peakLoad = points.reduce(
    (max, point) => Math.max(max, Math.round(point.load_factor * 100)),
    0,
  );
  const openSuggestions = (suggestions.data ?? []).filter((item) => item.status === "open");
  const fleetRows = fleet.data ?? [];

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={`Sri Lanka Railways · ${routeLabel} · next 14 days`}
        title={
          openSuggestions.length > 0
            ? `${openSuggestions.length} capacity ${openSuggestions.length === 1 ? "suggestion" : "suggestions"} ready for review`
            : "Sri Lanka Railways operations"
        }
        description="Manage routes, fares, carriage capacity, disruptions, counter bookings, and PNR check-in."
        action={
          <Button
            type="button"
            variant="outline"
            disabled={scan.isPending}
            onClick={() => scan.mutate()}
          >
            {scan.isPending ? "Scanning…" : "Scan demand"}
          </Button>
        }
      />

      <StatRow
        stats={[
          {
            value: `${peakLoad}%`,
            label: "Peak load in next 14 days",
            tone: peakLoad >= thresholdPct ? "problem" : "default",
          },
          {
            value: `${summary.data?.delayed_runs ?? 0} / ${summary.data?.cancelled_runs ?? 0}`,
            label: "Delayed / Cancelled today",
            tone:
              (summary.data?.delayed_runs ?? 0) + (summary.data?.cancelled_runs ?? 0) > 0
                ? "problem"
                : "default",
          },
          {
            value: String(load.data?.spare_carriages ?? 0),
            label: "Spare carriages at Kandy depot",
          },
          {
            value: `LKR ${(summary.data?.fare_revenue_lkr ?? 0).toLocaleString()}`,
            label: `Ticket revenue (${summary.data?.bookings_total ?? 0} PNRs)`,
          },
        ]}
      />

      <Tabs value={tab} onValueChange={setTab} className="gap-4">
        <TabsList>
          <TabsTrigger value="demand">Demand & runs</TabsTrigger>
          <TabsTrigger value="fleet">Fleet & schedules</TabsTrigger>
          <TabsTrigger value="bookings">Bookings & counter</TabsTrigger>
        </TabsList>

        <TabsContent value="demand" className="flex flex-col gap-4">
          <DemandSection
            trains={trains}
            trainNo={trainNo}
            onTrainChange={setTrainNo}
            travelClass={travelClass}
            onClassChange={setTravelClass}
            points={points}
            threshold={threshold}
            loading={load.isPending}
            openSuggestions={openSuggestions}
          />
        </TabsContent>

        <TabsContent value="fleet">
          <FleetSection
            trains={fleetRows}
            onSelectTrain={(selectedNo) => {
              setTrainNo(selectedNo);
              setTab("demand");
            }}
          />
        </TabsContent>

        <TabsContent value="bookings">
          <BookingsSection trains={fleetRows} runs={points} />
        </TabsContent>
      </Tabs>
    </StaffPortal>
  );
}
