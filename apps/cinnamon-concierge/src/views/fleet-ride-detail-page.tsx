import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertCircleIcon, ArrowLeftIcon } from "lucide-react";
import { Link, useParams } from "react-router";
import { PageFrame } from "@/components/page-frame";
import { ProtocolTrace } from "@/components/protocol-trace";
import { RideCard } from "@/components/ride-card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchFleetRide, refreshFleetRide } from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";
import { FLEET_POLL_MS } from "@/lib/fleet";

export function FleetRideDetailPage() {
  const { rideId = "" } = useParams();
  const auth = useStoredAuth();
  const queryClient = useQueryClient();

  const ride = useQuery({
    queryKey: ["fleet-ride", rideId, auth?.accessToken],
    queryFn: () => fetchFleetRide(auth?.accessToken ?? null, rideId),
    enabled: Boolean(auth?.accessToken && rideId),
    refetchInterval: FLEET_POLL_MS,
  });

  const recheck = useMutation({
    mutationFn: () => refreshFleetRide(auth?.accessToken ?? null, rideId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["fleet-ride", rideId] }),
  });

  const current = ride.data;
  const error = ride.error ?? recheck.error;

  return (
    <PageFrame width="wide">
      <Link
        to="/fleet/rides"
        className={buttonVariants({ variant: "ghost", size: "sm", className: "-ml-2 self-start" })}
      >
        <ArrowLeftIcon aria-hidden="true" />
        My rides
      </Link>
      {error && (
        <Alert variant="destructive">
          <AlertCircleIcon aria-hidden="true" />
          <AlertDescription>{error.message}</AlertDescription>
        </Alert>
      )}
      {current && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
          <RideCard
            ride={current}
            checking={recheck.isPending}
            onRecheck={() => recheck.mutate()}
          />
          <Card size="sm" className="self-start">
            <CardHeader>
              <CardTitle>Calls to CeylonGate</CardTitle>
              <CardDescription>
                Every live check and government event for this ride.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {current.trace.length > 0 ? (
                <ProtocolTrace steps={current.trace} defaultOpen />
              ) : (
                <p className="text-xs text-muted-foreground">
                  Scheduled directly from your Cinnamon trip itinerary. Press Check now to query
                  live status.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      )}
    </PageFrame>
  );
}
