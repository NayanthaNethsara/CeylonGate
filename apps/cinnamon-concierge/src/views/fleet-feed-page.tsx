import { useQuery } from "@tanstack/react-query";
import { AlertCircleIcon, RadioIcon, ShieldCheckIcon } from "lucide-react";
import { Link } from "react-router";
import { EmptyState, PageFrame, PageHeader } from "@/components/page-frame";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
    <PageFrame>
      <PageHeader
        title="Live feed"
        description="Government changes Cinnamon received from CeylonGate's partner event stream, newest first."
        actions={
          auth && (
            <span className="inline-flex items-center gap-2 rounded-full border border-success/30 bg-success/8 px-3 py-1 text-xs font-medium text-success">
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-success opacity-60" />
                <span className="relative inline-flex size-2 rounded-full bg-success" />
              </span>
              Listening
            </span>
          )
        }
      />

      {!auth && (
        <EmptyState
          icon={<ShieldCheckIcon className="size-5" aria-hidden="true" />}
          title="Sign in to follow the feed"
          action={
            <Button type="button" size="sm" onClick={openSignIn}>
              <ShieldCheckIcon aria-hidden="true" />
              Sign in
            </Button>
          }
        >
          Sign in to view the live government event feed.
        </EmptyState>
      )}

      {feed.error && (
        <Alert variant="destructive">
          <AlertCircleIcon aria-hidden="true" />
          <AlertDescription>{feed.error.message}</AlertDescription>
        </Alert>
      )}

      {auth && feed.data && feed.data.length === 0 && (
        <EmptyState icon={<RadioIcon className="size-5" aria-hidden="true" />} title="Nothing yet">
          When a railways officer delays or cancels a train, or a warden closes a park block, it
          appears here within seconds.
        </EmptyState>
      )}

      {feed.data && feed.data.length > 0 && (
        <ol className="relative flex flex-col gap-3 pl-6 before:absolute before:top-3 before:bottom-3 before:left-[7px] before:w-px before:bg-border">
          {feed.data.map((event, index) => (
            <li key={event.id ?? `${event.received_at}-${index}`} className="relative animate-rise">
              <span
                aria-hidden="true"
                className={
                  event.rides_updated.length > 0
                    ? "absolute top-5 -left-6 size-[15px] rounded-full border-[3px] border-background bg-warning"
                    : "absolute top-5 -left-6 size-[15px] rounded-full border-[3px] border-background bg-brand"
                }
              />
              <div className="flex flex-col gap-2 rounded-2xl border border-border bg-card p-5 shadow-(--card-shadow)">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-xs text-muted-foreground tabular-nums">
                    {clock(event.received_at)}
                  </span>
                  <Badge variant="default" className="font-mono text-[11px]">
                    {event.type}
                  </Badge>
                  {event.service && (
                    <Badge variant="outline" className="capitalize">
                      {event.service}
                    </Badge>
                  )}
                </div>
                <p className="text-[15px] font-semibold tracking-tight">
                  {[event.action, event.target].filter(Boolean).join(" · ") || "Update"}
                </p>
                {event.reason && (
                  <p className="text-sm text-muted-foreground">Reason: {event.reason}</p>
                )}
                <div className="text-xs">
                  {event.rides_updated.length === 0 ? (
                    <span className="text-muted-foreground">No rides affected</span>
                  ) : (
                    <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
                      <span className="font-medium text-warning">Re-planned:</span>
                      {event.rides_updated.map((id) => (
                        <Link
                          key={id}
                          to={`/fleet/rides/${id}`}
                          className="rounded-md bg-secondary px-1.5 py-0.5 font-mono text-foreground underline-offset-2 hover:underline"
                        >
                          {id}
                        </Link>
                      ))}
                    </span>
                  )}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
    </PageFrame>
  );
}
