import type { RideStatus } from "@/lib/api";

export const FLEET_POLL_MS = 4_000;

export const RIDE_STATUS_STYLES: Record<RideStatus, string> = {
  scheduled: "text-success border-success/40",
  rescheduled: "text-warning border-warning/40",
  cancelled: "text-destructive border-destructive/40",
};

export function formatLkr(amount: number) {
  return `LKR ${amount.toLocaleString()}`;
}
