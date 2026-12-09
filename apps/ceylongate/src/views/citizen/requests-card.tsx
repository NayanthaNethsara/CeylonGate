import { Link } from "react-router";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import type { CitizenRequest } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useCitizenRequests, useMarkCitizenRequestsSeen } from "@/lib/queries";

const WAITING_LABEL: Record<CitizenRequest["waiting_on"], TranslationKey> = {
  officer: "requests.waitingOfficer",
  citizen: "requests.waitingCitizen",
  none: "requests.closed",
};

/** Requests that wait on a warden or on the citizen, newest change first, with what changed. */
export function RequestsCard() {
  const { t, formatDateTime } = useI18n();
  const requests = useCitizenRequests();
  const markSeen = useMarkCitizenRequestsSeen();
  const rows = requests.data ?? [];
  const unread = rows.some((row) => row.unread);

  return (
    <SectionCard
      title={t("requests.title")}
      description={t("requests.description")}
      action={
        unread ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            disabled={markSeen.isPending}
            onClick={() => markSeen.mutate()}
          >
            {t("requests.markSeen")}
          </Button>
        ) : undefined
      }
    >
      {rows.length > 0 ? (
        <ul className="flex flex-col divide-y divide-border/60">
          {rows.map((row) => (
            <li key={row.id} className="flex flex-col gap-1.5 py-3 first:pt-0 last:pb-0">
              <div className="flex items-start justify-between gap-2">
                <span className="text-sm font-semibold text-foreground">{row.title}</span>
                <div className="flex shrink-0 items-center gap-1.5">
                  {row.unread && <Badge>{t("requests.new")}</Badge>}
                  <Badge variant={row.waiting_on === "citizen" ? "destructive" : "secondary"}>
                    {t(WAITING_LABEL[row.waiting_on])}
                  </Badge>
                </div>
              </div>
              {(row.note ?? row.status_message) && (
                <p className="text-[13px] leading-relaxed text-foreground">
                  {row.note ?? row.status_message}
                </p>
              )}
              <p className="font-mono text-[11px] text-muted-foreground">
                {row.ref} · {t("requests.lastChange", { date: formatDateTime(row.updated_at) })}
              </p>
              {row.waiting_on === "citizen" && (
                <Link
                  to={row.chat_id ? `/citizen/assistant?chat=${row.chat_id}` : "/citizen/assistant"}
                  className={buttonVariants({
                    variant: "outline",
                    size: "sm",
                    className: "self-start",
                  })}
                >
                  {t("requests.answer")}
                </Link>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <Note>{requests.isPending ? t("requests.loading") : t("requests.empty")}</Note>
      )}
    </SectionCard>
  );
}
