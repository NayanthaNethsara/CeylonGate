import type { KeyValue } from "@/components/section-card";
import type { ParkBlock, TrainStatus } from "@/lib/api";

export function parkBlockRows(blocks: ParkBlock[]): KeyValue[] {
  return blocks.map((block) => {
    const open = block.status === "open";
    const scheduled = open && block.closed_to;
    return {
      label: block.name,
      value: open
        ? scheduled
          ? `Open · closure planned ${block.closed_from} to ${block.closed_to}`
          : "Open"
        : `Closed until ${block.closed_to ?? "further notice"}${block.reason ? ` · ${block.reason}` : ""}`,
      tone: open && !scheduled ? "primary" : "problem",
    };
  });
}

export function trainStatusRows(trains: TrainStatus[]): KeyValue[] {
  return trains.map((train) => {
    const running = train.status === "running";
    const dates =
      train.cancelled_dates.length > 0 ? train.cancelled_dates.join(", ") : "scheduled dates";
    return {
      label: `${train.train_no} · ${train.name}`,
      value: running
        ? `Running (${train.origin} → ${train.destination}, ${train.depart_time})`
        : `Cancelled (${dates}${train.cancel_reason ? ` · ${train.cancel_reason}` : ""})`,
      tone: running ? "primary" : "problem",
    };
  });
}
