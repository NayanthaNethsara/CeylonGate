import { SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { AuditRow } from "@/lib/api/admin";
import { useI18n } from "@/lib/i18n/context";
import { useMe, useMyActivity } from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

/** The short facts an officer recorded with an action: dates, reason, note. */
function detailText(entry: AuditRow): string {
  const details = entry.details ?? {};
  const parts: string[] = [];
  const from = details.from;
  const to = details.to;
  if (typeof from === "string" && from !== "None") {
    parts.push(typeof to === "string" && to !== "None" && to !== from ? `${from} – ${to}` : from);
  }
  for (const key of ["reason", "note", "permit_no", "type"]) {
    const value = details[key];
    if (typeof value === "string" && value) parts.push(value);
  }
  return parts.join(" · ");
}

export function MyActivityPage() {
  const { t, formatDateTime, formatAction, formatStatus } = useI18n();
  const staff = useMe().data?.staff;
  const activity = useMyActivity();
  const rows = activity.data ?? [];

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={staff ? `${staff.department} · ${staff.office}` : t("staff.work.loadingWorkspace")}
        title={t("staff.activity.title")}
        description={t("staff.activity.description")}
      />
      <SectionCard title={t("staff.activity.listTitle")}>
        {rows.length > 0 ? (
          <Table className="min-w-170">
            <TableHeader>
              <TableRow>
                <TableHead>{t("staff.activity.colWhen")}</TableHead>
                <TableHead>{t("staff.activity.colAction")}</TableHead>
                <TableHead>{t("staff.activity.colRecord")}</TableHead>
                <TableHead>{t("staff.activity.colDetails")}</TableHead>
                <TableHead>{t("staff.activity.colResult")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((entry) => (
                <TableRow key={entry.seq}>
                  <TableCell className="tabular-nums">{formatDateTime(entry.ts)}</TableCell>
                  <TableCell className="text-foreground">
                    {formatAction(entry.action, entry.action)}
                  </TableCell>
                  <TableCell className="font-mono text-xs">{entry.resource}</TableCell>
                  <TableCell>{detailText(entry) || "—"}</TableCell>
                  <TableCell>
                    <Badge variant={entry.outcome === "allowed" ? "secondary" : "destructive"}>
                      {formatStatus(entry.outcome)}
                    </Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {activity.isPending ? t("staff.activity.loading") : t("staff.activity.empty")}
          </Note>
        )}
      </SectionCard>
    </StaffPortal>
  );
}
