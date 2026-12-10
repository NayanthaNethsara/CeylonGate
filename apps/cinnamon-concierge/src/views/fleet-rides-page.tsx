import { useQuery } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  ArrowRightIcon,
  BriefcaseIcon,
  CarFrontIcon,
  ChevronRightIcon,
  InboxIcon,
  PlusIcon,
  ShieldCheckIcon,
  TriangleAlertIcon,
} from "lucide-react";
import { Link } from "react-router";
import { cn } from "cn";
import { EmptyState, PageFrame, PageHeader } from "@/components/page-frame";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { listFleetRides } from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";
import { useConcierge } from "@/lib/concierge-context";
import { FLEET_POLL_MS, formatLkr, RIDE_STATUS_STYLES } from "@/lib/fleet";

export function FleetRidesPage() {
  const auth = useStoredAuth();
  const { openSignIn } = useConcierge();
  const rides = useQuery({
    queryKey: ["fleet-rides", auth?.accessToken],
    queryFn: () => listFleetRides(auth?.accessToken ?? null),
    enabled: Boolean(auth?.accessToken),
    refetchInterval: FLEET_POLL_MS,
  });

  return (
    <PageFrame>
      <PageHeader
        title="My rides"
        description="Rides you requested and station transfers booked with your Cinnamon trip. Each follows live train and park status."
        actions={
          <Link to="/fleet" className={buttonVariants({ size: "sm" })}>
            <PlusIcon aria-hidden="true" />
            Book a ride
          </Link>
        }
      />

      {!auth && (
        <EmptyState
          icon={<ShieldCheckIcon className="size-5" aria-hidden="true" />}
          title="Sign in to see your rides"
          action={
            <Button type="button" size="sm" onClick={openSignIn}>
              <ShieldCheckIcon aria-hidden="true" />
              Sign in
            </Button>
          }
        >
          Sign in to view your Cinnamon fleet rides.
        </EmptyState>
      )}

      {rides.error && (
        <Alert variant="destructive">
          <AlertCircleIcon aria-hidden="true" />
          <AlertDescription>{rides.error.message}</AlertDescription>
        </Alert>
      )}

      {auth && rides.data && rides.data.length === 0 && (
        <EmptyState
          icon={<InboxIcon className="size-5" aria-hidden="true" />}
          title="No rides yet"
          action={
            <Link to="/fleet" className={buttonVariants({ size: "sm", variant: "outline" })}>
              Book a ride
            </Link>
          }
        >
          Book a station drop-off, safari transfer, or complete a Cinnamon trip.
        </EmptyState>
      )}

      <ul className="flex flex-col gap-2.5">
        {rides.data?.map((ride) => (
          <li key={ride.ride_id} className="animate-rise">
            <Link
              to={`/fleet/rides/${ride.ride_id}`}
              className="group flex items-center gap-4 rounded-2xl border border-border/80 bg-card p-4 transition-all duration-200 hover:border-foreground/25 hover:shadow-[0_12px_30px_-18px_oklch(0.25_0.06_266/0.3)] sm:p-5"
            >
              <span className="hidden size-11 shrink-0 items-center justify-center rounded-xl bg-svc-fleet/10 text-svc-fleet sm:flex">
                <CarFrontIcon className="size-5" aria-hidden="true" />
              </span>
              <span className="flex min-w-0 flex-1 flex-col gap-1.5">
                <span className="flex flex-wrap items-center gap-2">
                  <span className="text-lg font-semibold tracking-tight tabular-nums">
                    {ride.pickup_at ?? "No pickup"}
                  </span>
                  <Badge
                    variant="outline"
                    className={cn("capitalize", RIDE_STATUS_STYLES[ride.status])}
                  >
                    {ride.status}
                  </Badge>
                  {ride.booked_by === "concierge" && (
                    <Badge variant="secondary">
                      <BriefcaseIcon aria-hidden="true" />
                      Booked with trip
                    </Badge>
                  )}
                </span>
                <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
                  <span>{ride.pickup}</span>
                  <ArrowRightIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                  <span>{ride.drop_off}</span>
                </span>
                <span className="text-xs text-muted-foreground">
                  <span className="font-mono">{ride.ride_date}</span> · {ride.riders}{" "}
                  {ride.riders === 1 ? "rider" : "riders"} · {formatLkr(ride.fare_lkr)}
                </span>
                {ride.changes.length > 0 && (
                  <span className="inline-flex items-start gap-1.5 text-xs text-warning">
                    <TriangleAlertIcon className="mt-px size-3.5 shrink-0" aria-hidden="true" />
                    {ride.changes[ride.changes.length - 1].message}
                  </span>
                )}
              </span>
              <ChevronRightIcon
                className="size-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </PageFrame>
  );
}
