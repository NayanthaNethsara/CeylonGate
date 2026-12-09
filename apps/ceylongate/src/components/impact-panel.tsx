import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note } from "@/components/typography";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ImpactReport } from "@/lib/api/admin";
import { useI18n } from "@/lib/i18n/context";

function formatPercent(rate: number | null, hiddenLabel: string): string {
  if (rate === null) return hiddenLabel;
  return `${Math.round(rate * 100)}%`;
}

function formatCount(value: number | null, hiddenLabel: string): string {
  if (value === null) return hiddenLabel;
  return value.toLocaleString();
}

export function ImpactPanel({
  data,
  isPending,
  error,
}: {
  data?: ImpactReport;
  isPending: boolean;
  error?: Error | null;
}) {
  const { t, localizeApiError } = useI18n();

  if (isPending) {
    return <Note>{t("impact.loading")}</Note>;
  }
  if (error || !data) {
    return <Note>{error ? localizeApiError(error) : t("impact.unavailable")}</Note>;
  }

  const hiddenLabel = t("impact.hiddenSmall", { min: data.min_count });

  return (
    <div className="flex flex-col gap-5">
      <StatRow
        stats={[
          {
            value: formatCount(data.office_trips_avoided.total, hiddenLabel),
            label: t("impact.stat.tripsAvoided"),
            tone: "primary",
          },
          {
            value: formatPercent(data.one_tap.rate, hiddenLabel),
            label: t("impact.stat.oneTap"),
          },
          {
            value: formatPercent(data.languages.sinhala_tamil_share, hiddenLabel),
            label: t("impact.stat.siTaShare"),
          },
          {
            value: formatPercent(data.reminders.rate, hiddenLabel),
            label: t("impact.stat.reminders"),
          },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-2">
        <SectionCard
          title={t("impact.decisionTimeTitle")}
          description={t("impact.decisionTimeDesc")}
        >
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("impact.colKind")}</TableHead>
                <TableHead className="text-right">{t("impact.colSettled")}</TableHead>
                <TableHead className="text-right">{t("impact.colMedianTime")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.time_to_decision.map((row) => (
                <TableRow key={row.kind}>
                  <TableCell className="font-medium">{row.label}</TableCell>
                  <TableCell className="text-right tabular-nums">
                    {formatCount(row.count, hiddenLabel)}
                  </TableCell>
                  <TableCell className="text-right tabular-nums">
                    {row.median_minutes === null
                      ? hiddenLabel
                      : t("impact.minutesValue", { minutes: row.median_minutes })}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </SectionCard>

        <SectionCard title={t("impact.languagesTitle")} description={t("impact.languagesDesc")}>
          <div className="flex flex-col gap-3">
            <KeyValueList
              items={[
                {
                  label: t("impact.lang.si"),
                  value: formatCount(data.languages.by_language.si, hiddenLabel),
                },
                {
                  label: t("impact.lang.ta"),
                  value: formatCount(data.languages.by_language.ta, hiddenLabel),
                },
                {
                  label: t("impact.lang.en"),
                  value: formatCount(data.languages.by_language.en, hiddenLabel),
                },
              ]}
            />
            <div className="flex flex-col gap-1 border-t border-border/60 pt-3 text-xs text-muted-foreground">
              <span>
                {data.one_tap.confirmed === null || data.one_tap.offered === null
                  ? `${t("impact.stat.oneTap")}: ${hiddenLabel}`
                  : t("impact.oneTapRatio", {
                      confirmed: formatCount(data.one_tap.confirmed, hiddenLabel),
                      offered: formatCount(data.one_tap.offered, hiddenLabel),
                    })}
              </span>
              <span>
                {data.reminders.answered === null || data.reminders.sent === null
                  ? `${t("impact.stat.reminders")}: ${hiddenLabel}`
                  : t("impact.remindersRatio", {
                      answered: formatCount(data.reminders.answered, hiddenLabel),
                      sent: formatCount(data.reminders.sent, hiddenLabel),
                    })}
              </span>
            </div>
          </div>
        </SectionCard>
      </div>

      <SectionCard title={t("impact.assumptionsTitle")} description={t("impact.assumptionsDesc")}>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>{t("impact.colKind")}</TableHead>
              <TableHead className="text-right">{t("impact.colVisitsEach")}</TableHead>
              <TableHead className="text-right">{t("impact.colSettled")}</TableHead>
              <TableHead className="text-right">{t("impact.colTripsAvoided")}</TableHead>
              <TableHead>{t("impact.colAssumption")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.office_trips_avoided.by_kind.map((row) => (
              <TableRow key={row.kind}>
                <TableCell className="font-medium">{row.label}</TableCell>
                <TableCell className="text-right tabular-nums">{row.visits_per_request}</TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatCount(row.completed, hiddenLabel)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatCount(row.trips_avoided, hiddenLabel)}
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">{row.assumption}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </SectionCard>
    </div>
  );
}
