import { useQuery } from "@tanstack/react-query";
import { RadioIcon } from "lucide-react";
import { Link } from "react-router";
import { PageHeader } from "@/components/page-header";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { fetchFeed } from "@/lib/api";
import { POLL_MS, useToken } from "@/lib/session";

function clock(iso: string) {
  return iso.slice(11, 19);
}

export function FeedPage() {
  const token = useToken();
  const feed = useQuery({
    queryKey: ["feed", token],
    queryFn: () => fetchFeed(token!),
    refetchInterval: POLL_MS,
  });

  return (
    <>
      <PageHeader
        title="Live feed"
        description="Government changes Uber received from CeylonGate's partner event stream, newest first."
      />
      {feed.error && (
        <Alert variant="destructive">
          <AlertDescription>{feed.error.message}</AlertDescription>
        </Alert>
      )}
      {feed.data && feed.data.length === 0 && (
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
                      <Link key={id} to={`/rides/${id}`} className="font-mono underline">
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
    </>
  );
}
