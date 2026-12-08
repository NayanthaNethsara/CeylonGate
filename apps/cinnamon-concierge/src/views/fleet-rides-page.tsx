import { useQuery } from "@tanstack/react-query";
import {
  ArrowRightIcon,
  BriefcaseIcon,
  ChevronRightIcon,
  InboxIcon,
  ShieldCheckIcon,
} from "lucide-react";
import { Link } from "react-router";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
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
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 px-4 py-6 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <h2 className="text-2xl font-semibold tracking-tight">My rides</h2>
          <p className="text-sm text-muted-foreground">
            Rides you requested and station transfers booked with your Cinnamon trip. Each follows
            live train and park status.
          </p>
        </div>
        <Link to="/fleet" className={buttonVariants({ size: "sm" })}>
          Book a ride
        </Link>
      </div>

      {!auth && (
        <Card>
          <CardContent className="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            Sign in to view your Cinnamon fleet rides.
            <Button type="button" size="sm" onClick={openSignIn}>
              <ShieldCheckIcon aria-hidden="true" />
              Sign in
            </Button>
          </CardContent>
        </Card>
      )}

      {rides.error && (
        <Alert variant="destructive">
          <AlertDescription>{rides.error.message}</AlertDescription>
        </Alert>
      )}

      {auth && rides.data && rides.data.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            <InboxIcon className="size-5" aria-hidden="true" />
            No rides yet. Book a station drop-off, safari transfer, or complete a Cinnamon trip.
          </CardContent>
        </Card>
      )}

      <ul className="flex flex-col gap-2">
        {rides.data?.map((ride) => (
          <li key={ride.ride_id}>
            <Link
              to={`/fleet/rides/${ride.ride_id}`}
              className="group flex items-center justify-between gap-4 border border-border bg-card p-4 transition-colors hover:border-foreground/40"
            >
              <span className="flex min-w-0 flex-col gap-1">
                <span className="flex flex-wrap items-center gap-2">
                  <Badge variant="outline" className={RIDE_STATUS_STYLES[ride.status]}>
                    {ride.status}
                  </Badge>
                  {ride.booked_by === "concierge" && (
                    <Badge variant="secondary">
                      <BriefcaseIcon aria-hidden="true" />
                      Booked with trip
                    </Badge>
                  )}
                  <span className="font-mono text-xs text-muted-foreground">{ride.ride_date}</span>
                </span>
                <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
                  <span className="tabular-nums">{ride.pickup_at ?? "No pickup"}</span>
                  <span>· {ride.pickup}</span>
                  <ArrowRightIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                  <span>{ride.drop_off}</span>
                </span>
                <span className="text-xs text-muted-foreground">
                  {ride.riders} {ride.riders === 1 ? "rider" : "riders"} ·{" "}
                  {formatLkr(ride.fare_lkr)}
                </span>
                {ride.changes.length > 0 && (
                  <span className="text-xs text-warning">
                    {ride.changes[ride.changes.length - 1].message}
                  </span>
                )}
              </span>
              <ChevronRightIcon
                className="size-4 shrink-0 text-muted-foreground group-hover:text-foreground"
                aria-hidden="true"
              />
            </Link>
          </li>
        ))}
      </ul>
    </main>
  );
}
