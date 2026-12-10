import type { RideStatus } from "@/lib/api";

export const FLEET_POLL_MS = 4_000;

export const RIDE_STATUS_STYLES: Record<RideStatus, string> = {
  planned: "text-muted-foreground border-border",
  scheduled: "text-success border-success/40",
  rescheduled: "text-warning border-warning/40",
  cancelled: "text-destructive border-destructive/40",
};

export function formatLkr(amount: number) {
  return `LKR ${amount.toLocaleString()}`;
}

/** "2026-12-14T09:00" as "Sun 14 Dec, 09:00". */
export function formatWhen(iso: string) {
  const when = new Date(iso);
  if (Number.isNaN(when.getTime())) return iso;
  const day = when.toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
  });
  const time = when.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  return `${day}, ${time}`;
}
