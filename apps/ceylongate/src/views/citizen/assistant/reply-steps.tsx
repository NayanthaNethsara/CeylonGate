import { CheckIcon, TriangleAlertIcon } from "lucide-react";
import type { ProtocolTraceItem } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";

// What each step the assistant took looked at, in the citizen's words. Steps not listed
// (routing, guardrails, the answer check) are shown as the line's verdict, not as sources.
const SOURCES: Record<string, TranslationKey> = {
  "railways.search_trains": "assistant.step.trains",
  "railways.get_train_schedule": "assistant.step.timetable",
  "railways.get_booking": "assistant.step.ticket",
  "wildlife.list_parks": "assistant.step.parkFees",
  "wildlife.get_park_status": "assistant.step.parkStatus",
  "wildlife.search_slots": "assistant.step.slots",
  "wildlife.get_permit": "assistant.step.permit",
  "wildlife.group_permit_requests": "assistant.step.groupRequests",
  "a2a.get_task": "assistant.step.groupRequests",
  "citizen.requests": "assistant.step.requests",
  "citizen.request": "assistant.step.requests",
  "citizen.profile": "assistant.step.profile",
  "citizen.alerts": "assistant.step.alerts",
  "citizen.bookings": "assistant.step.bookings",
  "citizen.consents": "assistant.step.consents",
  "citizen.data_log": "assistant.step.dataLog",
};

/** One quiet line under a reply: which services it was read from, and whether the answer
 *  was checked against them. Nothing for a plain greeting. */
export function ReplySteps({ steps }: { steps: ProtocolTraceItem[] }) {
  const { t } = useI18n();
  const sources = [
    ...new Set(steps.flatMap((step) => (SOURCES[step.name] ? [SOURCES[step.name]] : []))),
  ];
  const failed = steps.some((step) => step.status === "error" && SOURCES[step.name]);
  const verified = steps.some((step) => step.name === "verifier.approved");
  if (sources.length === 0 && !failed) return null;

  return (
    <div className="mt-3 flex flex-col gap-1 border-t border-border/50 pt-2 text-xs text-muted-foreground">
      {sources.length > 0 && (
        <p>
          <span className="font-medium text-foreground/80">{t("assistant.step.checked")}</span>{" "}
          {sources.map((key) => t(key)).join(" · ")}
        </p>
      )}
      {failed ? (
        <p className="flex items-center gap-1.5 text-amber-700 dark:text-amber-400">
          <TriangleAlertIcon className="size-3.5" aria-hidden="true" />
          {t("assistant.step.failed")}
        </p>
      ) : (
        verified && (
          <p className="flex items-center gap-1.5">
            <CheckIcon className="size-3.5 text-primary" aria-hidden="true" />
            {t("assistant.step.verified")}
          </p>
        )
      )}
    </div>
  );
}
