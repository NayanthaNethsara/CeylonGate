import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeftIcon, Loader2Icon, ShieldXIcon } from "lucide-react";
import { Link, useParams } from "react-router";
import { ProtocolTrace } from "@/components/protocol-trace";
import { RideCard } from "@/components/ride-card";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchRide, refreshRide, tryBooking } from "@/lib/api";
import { POLL_MS, useToken } from "@/lib/session";

export function RidePage() {
  const { rideId = "" } = useParams();
  const token = useToken();
  const queryClient = useQueryClient();

  const ride = useQuery({
    queryKey: ["ride", rideId, token],
    queryFn: () => fetchRide(token!, rideId),
    refetchInterval: POLL_MS,
  });

  const recheck = useMutation({
    mutationFn: () => refreshRide(token!, rideId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["ride", rideId] }),
  });

  const attempt = useMutation({
    mutationFn: () => tryBooking(token!, rideId),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["ride", rideId] }),
  });

  const current = ride.data;
  const error = ride.error ?? recheck.error;
  const bookingLabel =
    current?.kind === "safari" ? "Try to book the safari permit" : "Try to book a train seat";

  return (
    <>
      <Link
        to="/rides"
        className={buttonVariants({ variant: "ghost", size: "sm", className: "self-start" })}
      >
        <ArrowLeftIcon aria-hidden="true" />
        My rides
      </Link>
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error.message}</AlertDescription>
        </Alert>
      )}
      {current && (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
          <RideCard
            ride={current}
            checking={recheck.isPending}
            onRecheck={() => recheck.mutate()}
          />
          <div className="flex flex-col gap-4">
            <Card size="sm">
              <CardHeader>
                <CardTitle className="text-base">Calls to CeylonGate</CardTitle>
                <CardDescription>
                  Every read and every government event for this ride.
                </CardDescription>
              </CardHeader>
              <CardContent>
                <ProtocolTrace steps={current.trace} />
              </CardContent>
            </Card>
            <Card size="sm">
              <CardHeader>
                <CardTitle className="text-base">Test the limit</CardTitle>
                <CardDescription>
                  Ask CeylonGate to book for the rider with Uber&apos;s read-only access.
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-xs">
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={() => attempt.mutate()}
                  disabled={attempt.isPending}
                >
                  {attempt.isPending ? (
                    <Loader2Icon className="animate-spin" aria-hidden="true" />
                  ) : (
                    <ShieldXIcon aria-hidden="true" />
                  )}
                  {bookingLabel}
                </Button>
                {attempt.data && (
                  <Alert variant={attempt.data.refused ? "destructive" : "default"}>
                    <AlertDescription>
                      <span className="block font-mono text-[11px] font-semibold">
                        {attempt.data.refused ? "Refused" : "Allowed"} · {attempt.data.code}
                      </span>
                      {attempt.data.refused
                        ? `CeylonGate refused ${attempt.data.tool}: ${attempt.data.message}. The attempt is in the government audit chain.`
                        : attempt.data.message}
                    </AlertDescription>
                  </Alert>
                )}
                {attempt.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{attempt.error.message}</AlertDescription>
                  </Alert>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
