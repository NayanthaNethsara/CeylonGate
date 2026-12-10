import { ArrowRightIcon, BotIcon, BriefcaseIcon, RefreshCwIcon, UserRoundIcon } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Ride } from "@/lib/api";
import { formatLkr, formatWhen, RIDE_STATUS_STYLES } from "@/lib/fleet";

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
            <Badge variant="outline" className={`capitalize ${RIDE_STATUS_STYLES[ride.status]}`}>
              {ride.status}
            </Badge>
            {ride.booked_by === "concierge" && (
              <Badge variant="secondary">
                <BriefcaseIcon aria-hidden="true" />
                Booked with trip
              </Badge>
            )}
          </div>
          <Button variant="outline" size="xs" onClick={onRecheck} disabled={checking}>
            <RefreshCwIcon className={checking ? "animate-spin" : undefined} aria-hidden="true" />
            Check now
          </Button>
        </div>
        <CardTitle className="text-4xl font-semibold tracking-[-0.03em] tabular-nums">
          {ride.pickup_at ?? "No pickup"}
        </CardTitle>
        {ride.title && <p className="text-sm font-medium text-foreground">{ride.title}</p>}
        <CardDescription>
          Pickup on {ride.ride_date} · {ride.riders} {ride.riders === 1 ? "rider" : "riders"} ·{" "}
          {formatLkr(ride.fare_lkr)}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="flex flex-wrap items-center gap-2 text-[15px] font-semibold tracking-tight">
          {ride.pickup}
          <ArrowRightIcon className="size-4 text-muted-foreground" aria-hidden="true" />
          {ride.drop_off}
        </p>

        {ride.train && (
          <dl className="grid grid-cols-2 gap-3 rounded-xl border border-svc-rail/20 bg-svc-rail/5 p-3.5 text-xs sm:grid-cols-4">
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
          <dl className="grid grid-cols-2 gap-3 rounded-xl border border-svc-wildlife/20 bg-svc-wildlife/5 p-3.5 text-xs sm:grid-cols-3">
            <Fact label="Park" value={ride.park.park} />
            <Fact label="Block" value={ride.park.block_name} />
            <Fact label={`${ride.park.session} gate`} value={ride.park.gate_time} />
          </dl>
        )}

        {ride.status === "planned" && ride.dispatch_at && (
          <p className="flex items-start gap-2.5 rounded-xl border border-dashed border-border bg-secondary/60 px-3.5 py-3 text-sm leading-relaxed">
            <BotIcon className="mt-0.5 size-4 shrink-0 text-brand-ink" aria-hidden="true" />
            <span>
              Saved, not dispatched. The fleet agent re-checks the train or park and assigns a
              driver from <strong className="font-semibold">{formatWhen(ride.dispatch_at)}</strong>.
            </span>
          </p>
        )}
        {ride.driver && ride.status !== "planned" && ride.status !== "cancelled" && (
          <p className="flex items-center gap-2.5 rounded-xl border border-success/30 bg-success/8 px-3.5 py-3 text-sm">
            <UserRoundIcon className="size-4 shrink-0 text-success" aria-hidden="true" />
            <span>
              <strong className="font-semibold">{ride.driver}</strong> · {ride.vehicle} ·{" "}
              <span className="tabular font-mono text-xs">{ride.plate}</span>
            </span>
          </p>
        )}

        <p className="text-sm leading-relaxed text-muted-foreground">{ride.reply}</p>

        {ride.changes.length > 0 && (
          <section aria-label="Changes" className="flex flex-col gap-2">
            <h2 className="text-base font-semibold tracking-tight">Changes</h2>
            <ol className="flex flex-col gap-2">
              {ride.changes.map((change, index) => (
                <li
                  key={`${change.at}-${index}`}
                  className="rounded-lg border border-warning/30 bg-warning/8 px-3 py-2 text-sm"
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
