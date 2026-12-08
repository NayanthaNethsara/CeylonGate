import { useQuery } from "@tanstack/react-query";
import { ArrowRightIcon, ChevronRightIcon, HandshakeIcon, InboxIcon } from "lucide-react";
import { Link } from "react-router";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { listRides } from "@/lib/api";
import { formatLkr, partnerName, POLL_MS, STATUS_STYLES, useToken } from "@/lib/session";

export function RidesPage() {
  const token = useToken();
  const rides = useQuery({
    queryKey: ["rides", token],
    queryFn: () => listRides(token!),
    refetchInterval: POLL_MS,
  });

  return (
    <>
      <PageHeader
        title="My rides"
        description="Rides you booked, and rides a hotel booked for you. Each one follows live train and park status."
        action={
          <Link to="/" className={buttonVariants({ size: "sm" })}>
            Book a ride
          </Link>
        }
      />
      {rides.error && (
        <Alert variant="destructive">
          <AlertDescription>{rides.error.message}</AlertDescription>
        </Alert>
      )}
      {rides.data && rides.data.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-start gap-2 text-sm text-muted-foreground">
            <InboxIcon className="size-5" aria-hidden="true" />
            No rides yet. Book one, or complete a Cinnamon Life trip and its station transfer
            appears here.
          </CardContent>
        </Card>
      )}
      <ul className="flex flex-col gap-3">
        {rides.data?.map((ride) => (
          <li key={ride.ride_id}>
            <Link
              to={`/rides/${ride.ride_id}`}
              className="group flex items-center gap-4 border border-border bg-card p-4 transition-colors hover:border-foreground/40"
            >
              <span className="w-20 shrink-0 text-2xl font-semibold tracking-tight tabular-nums">
                {ride.pickup_at ?? "--:--"}
              </span>
              <span className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="flex flex-wrap items-center gap-2">
                  <Badge variant="outline" className={STATUS_STYLES[ride.status]}>
                    {ride.status}
                  </Badge>
                  {ride.booked_by && (
                    <Badge variant="secondary">
                      <HandshakeIcon aria-hidden="true" />
                      {partnerName(ride.booked_by)}
                    </Badge>
                  )}
                  <span className="text-xs text-muted-foreground">
                    {ride.ride_date} · {formatLkr(ride.fare_lkr)}
                  </span>
                </span>
                <span className="flex flex-wrap items-center gap-1.5 text-sm font-medium">
                  {ride.pickup}
                  <ArrowRightIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                  {ride.drop_off}
                </span>
                {ride.changes.length > 0 && (
                  <span className="truncate text-xs text-warning">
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
    </>
  );
}
