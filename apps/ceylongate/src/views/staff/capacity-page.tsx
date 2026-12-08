import { useState } from "react";
import { StatRow } from "@/components/stat-row";
import { PageHeader } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useI18n } from "@/lib/i18n/context";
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
  const { t, formatCurrency } = useI18n();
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
        eyebrow={t("staff.railways.eyebrow", { route: routeLabel })}
        title={
          openSuggestions.length > 0
            ? t(
                openSuggestions.length === 1
                  ? "staff.railways.suggestionsSingular"
                  : "staff.railways.suggestionsPlural",
                { count: openSuggestions.length },
              )
            : t("staff.railways.opsTitle")
        }
        description={t("staff.railways.opsDescription")}
        action={
          <Button
            type="button"
            variant="outline"
            disabled={scan.isPending}
            onClick={() => scan.mutate()}
          >
            {scan.isPending ? t("staff.railways.scanning") : t("staff.railways.scanDemand")}
          </Button>
        }
      />

      <StatRow
        stats={[
          {
            value: `${peakLoad}%`,
            label: t("staff.railways.peakLoad"),
            tone: peakLoad >= thresholdPct ? "problem" : "default",
          },
          {
            value: `${summary.data?.delayed_runs ?? 0} / ${summary.data?.cancelled_runs ?? 0}`,
            label: t("staff.railways.delayedCancelled"),
            tone:
              (summary.data?.delayed_runs ?? 0) + (summary.data?.cancelled_runs ?? 0) > 0
                ? "problem"
                : "default",
          },
          {
            value: String(load.data?.spare_carriages ?? 0),
            label: t("staff.railways.spareCarriages"),
          },
          {
            value: formatCurrency(summary.data?.fare_revenue_lkr ?? 0),
            label: t("staff.railways.ticketRevenue", { count: summary.data?.bookings_total ?? 0 }),
          },
        ]}
      />

      <Tabs value={tab} onValueChange={setTab} className="gap-4">
        <TabsList>
          <TabsTrigger value="demand">{t("staff.railways.tabDemand")}</TabsTrigger>
          <TabsTrigger value="fleet">{t("staff.railways.tabFleet")}</TabsTrigger>
          <TabsTrigger value="bookings">{t("staff.railways.tabBookings")}</TabsTrigger>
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
