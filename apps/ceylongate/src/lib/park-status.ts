import type { KeyValue } from "@/components/section-card";
import type { ParkBlock, TrainStatus } from "@/lib/api";
import type { TranslationKey, TranslationParams } from "@/lib/i18n/types";

type Translator = (key: TranslationKey, params?: TranslationParams) => string;

export function parkBlockRows(blocks: ParkBlock[], t?: Translator): KeyValue[] {
  return blocks.map((block) => {
    const open = block.status === "open";
    const scheduled = open && block.closed_to;
    const until = block.closed_to ?? (t ? t("staff.status.furtherNotice") : "further notice");
    const reason = block.reason ? ` · ${block.reason}` : "";
    return {
      label: block.name,
      value: open
        ? scheduled
          ? t
            ? t("staff.status.openPlanned", {
                from: block.closed_from ?? "",
                to: block.closed_to ?? "",
              })
            : `Open · closure planned ${block.closed_from} to ${block.closed_to}`
          : t
            ? t("staff.status.open")
            : "Open"
        : t
          ? t("staff.status.closedUntil", { until, reason })
          : `Closed until ${until}${reason}`,
      tone: open && !scheduled ? "primary" : "problem",
    };
  });
}

export function trainStatusRows(trains: TrainStatus[], t?: Translator): KeyValue[] {
  return trains.map((train) => {
    const running = train.status === "running";
    const dates =
      train.cancelled_dates.length > 0
        ? train.cancelled_dates.join(", ")
        : t
          ? t("staff.status.scheduledDates")
          : "scheduled dates";
    const reason = train.cancel_reason ? ` · ${train.cancel_reason}` : "";
    return {
      label: `${train.train_no} · ${train.name}`,
      value: running
        ? t
          ? t("staff.status.runningDetail", {
              origin: train.origin,
              destination: train.destination,
              time: train.depart_time,
            })
          : `Running (${train.origin} → ${train.destination}, ${train.depart_time})`
        : t
          ? t("staff.status.cancelledDetail", { dates, reason })
          : `Cancelled (${dates}${reason})`,
      tone: running ? "primary" : "problem",
    };
  });
}
