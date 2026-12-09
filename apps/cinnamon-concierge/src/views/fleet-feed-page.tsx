import { useQuery } from "@tanstack/react-query";
import { RadioIcon, ShieldCheckIcon } from "lucide-react";
import { Link } from "react-router";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { fetchFleetFeed } from "@/lib/api";
import { useStoredAuth } from "@/lib/auth";
import { useConcierge } from "@/lib/concierge-context";
import { FLEET_POLL_MS } from "@/lib/fleet";

function clock(iso: string) {
  return iso.slice(11, 19);
}

export function FleetFeedPage() {
  const auth = useStoredAuth();
  const { openSignIn } = useConcierge();
  const feed = useQuery({
    queryKey: ["fleet-feed", auth?.accessToken],
    queryFn: () => fetchFleetFeed(auth?.accessToken ?? null),
    enabled: Boolean(auth?.accessToken),
    refetchInterval: FLEET_POLL_MS,
  });

  return (
    <main className="mx-auto flex w-full max-w-4xl flex-1 flex-col gap-4 px-4 py-6 sm:px-6">
      <div className="flex flex-col gap-1">
        <h2 className="text-2xl font-semibold tracking-tight">Live feed</h2>
        <p className="text-sm text-muted-foreground">
          Government changes Cinnamon received from CeylonGate&apos;s partner event stream, newest
          first.
        </p>
      </div>

      {!auth && (
        <Card>
          <CardContent className="flex flex-col items-start gap-3 text-sm text-muted-foreground">
            Sign in to view the live government event feed.
            <Button type="button" size="sm" onClick={openSignIn}>
              <ShieldCheckIcon aria-hidden="true" />
              Sign in
            </Button>
          </CardContent>
        </Card>
      )}

      {feed.error && (
        <Alert variant="destructive">
          <AlertDescription>{feed.error.message}</AlertDescription>
        </Alert>
      )}

      {auth && feed.data && feed.data.length === 0 && (
        <Card>
          <CardContent className="flex flex-col items-start gap-2 text-sm text-muted-foreground">
            <RadioIcon className="size-5" aria-hidden="true" />
            Nothing yet. When a railways officer delays or cancels a train, or a warden closes a
            park block, it appears here within seconds.
          </CardContent>
        </Card>
      )}

      <ol className="flex flex-col gap-2">
        {feed.data?.map((event, index) => (
          <li
            key={event.id ?? `${event.received_at}-${index}`}
            className="flex flex-col gap-1.5 border border-border bg-card p-4 sm:flex-row sm:items-start sm:gap-4"
          >
            <span className="w-20 shrink-0 font-mono text-xs text-muted-foreground tabular-nums">
              {clock(event.received_at)}
            </span>
            <span className="flex min-w-0 flex-1 flex-col gap-1">
              <span className="flex flex-wrap items-center gap-2">
                <Badge variant="default" className="font-mono text-[10px]">
                  {event.type}
                </Badge>
                {event.service && <Badge variant="outline">{event.service}</Badge>}
              </span>
              <span className="text-sm font-medium">
                {[event.action, event.target].filter(Boolean).join(" · ") || "Update"}
              </span>
              {event.reason && (
                <span className="text-xs text-muted-foreground">Reason: {event.reason}</span>
              )}
              <span className="text-xs">
                {event.rides_updated.length === 0 ? (
                  <span className="text-muted-foreground">No rides affected</span>
                ) : (
                  <span className="flex flex-wrap gap-x-2">
                    <span className="text-warning">Re-planned:</span>
                    {event.rides_updated.map((id) => (
                      <Link key={id} to={`/fleet/rides/${id}`} className="font-mono underline">
                        {id}
                      </Link>
                    ))}
                  </span>
                )}
              </span>
            </span>
          </li>
        ))}
      </ol>
    </main>
  );
}
