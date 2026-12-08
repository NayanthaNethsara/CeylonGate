import { ArrowRightIcon, HandshakeIcon, RefreshCwIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Ride } from "@/lib/api";
import { formatLkr, partnerName, STATUS_STYLES } from "@/lib/session";

export function RideCard({
  ride,
  checking,
  onRecheck,
}: {
  ride: Ride;
  checking: boolean;
  onRecheck: () => void;
}) {
  return (
    <Card>
      <CardHeader className="border-b">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline" className={STATUS_STYLES[ride.status]}>
              {ride.status}
            </Badge>
            {ride.booked_by && (
              <Badge variant="secondary">
                <HandshakeIcon aria-hidden="true" />
                Booked by {partnerName(ride.booked_by)}
              </Badge>
            )}
          </div>
          <Button variant="outline" size="xs" onClick={onRecheck} disabled={checking}>
            <RefreshCwIcon className={checking ? "animate-spin" : undefined} aria-hidden="true" />
            Check now
          </Button>
        </div>
        <CardTitle className="text-4xl tracking-tight normal-case tabular-nums">
          {ride.pickup_at ?? "No pickup"}
        </CardTitle>
        <CardDescription>
          Pickup on {ride.ride_date} · {ride.riders} {ride.riders === 1 ? "rider" : "riders"} ·{" "}
          {formatLkr(ride.fare_lkr)}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="flex flex-wrap items-center gap-2 text-sm font-medium">
          {ride.pickup}
          <ArrowRightIcon className="size-4 text-muted-foreground" aria-hidden="true" />
          {ride.drop_off}
        </p>

        {ride.train && (
          <dl className="grid grid-cols-2 gap-3 border border-border/60 bg-muted/40 p-3 text-xs sm:grid-cols-4">
            <Fact label="Train" value={`${ride.train.train_no} ${ride.train.name}`} />
            <Fact label="Departs" value={ride.train.depart_time} />
            <Fact
              label="Status"
              value={
                ride.train.delay_minutes
                  ? `${ride.train.status}, +${ride.train.delay_minutes} min`
                  : ride.train.status
              }
            />
            <Fact label="Platform" value={ride.train.platform ?? "Not announced"} />
          </dl>
        )}

        {ride.park && (
          <dl className="grid grid-cols-2 gap-3 border border-border/60 bg-muted/40 p-3 text-xs sm:grid-cols-3">
            <Fact label="Park" value={ride.park.park} />
            <Fact label="Block" value={ride.park.block_name} />
            <Fact label={`${ride.park.session} gate`} value={ride.park.gate_time} />
          </dl>
        )}

        <p className="text-sm text-muted-foreground">{ride.reply}</p>

        {ride.changes.length > 0 && (
          <section aria-label="Changes" className="flex flex-col gap-2">
            <h2 className="text-xs font-semibold tracking-wider uppercase">Changes</h2>
            <ol className="flex flex-col gap-2">
              {ride.changes.map((change, index) => (
                <li
                  key={`${change.at}-${index}`}
                  className="border-l-2 border-warning pl-3 text-sm"
                >
                  <span className="block text-xs text-muted-foreground">
                    {change.at} · {change.source}
                  </span>
                  {change.message}
                </li>
              ))}
            </ol>
          </section>
        )}
      </CardContent>
    </Card>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-0.5">
      <dt className="text-muted-foreground capitalize">{label}</dt>
      <dd className="font-medium capitalize">{value}</dd>
    </div>
  );
}
