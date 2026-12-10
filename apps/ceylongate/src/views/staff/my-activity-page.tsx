import { useState } from "react";
import { SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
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

// Reads an officer makes while helping a citizen (searches, status checks). They are on the
// record, but they change nothing, so the page shows changes first.
const LOOKUP =
  /\.(search_|get_|list_)|\.(park_status|summary|network_summary|train_runs|block_bookings|closure_effect|cancellation_effect|pending_refunds|group_permit_requests)$/;

/** A record's name as officers say it: "Yala Block 4" for yala-b4. */
function recordLabel(resource: string): string {
  const block = /^([a-z]+)-b(\d+)$/.exec(resource);
  if (block) return `${block[1].charAt(0).toUpperCase()}${block[1].slice(1)} Block ${block[2]}`;
  return resource;
}

export function MyActivityPage() {
  const { t, formatDateTime, formatAction, formatStatus } = useI18n();
  const staff = useMe().data?.staff;
  const activity = useMyActivity();
  const [showLookups, setShowLookups] = useState(false);
  const all = activity.data ?? [];
  const rows = showLookups ? all : all.filter((entry) => !LOOKUP.test(entry.action));
  const hidden = all.length - rows.length;

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={staff ? `${staff.department} · ${staff.office}` : t("staff.work.loadingWorkspace")}
        title={t("staff.activity.title")}
        description={t("staff.activity.description")}
      />
      <SectionCard
        title={t("staff.activity.listTitle")}
        description={hidden > 0 ? t("staff.activity.lookupsHidden") : undefined}
        action={
          <label className="flex items-center gap-2 text-xs text-muted-foreground">
            <Switch checked={showLookups} onCheckedChange={setShowLookups} />
            {t("staff.activity.showLookups")}
          </label>
        }
      >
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
                    {formatAction(entry.action, entry.action.replaceAll(/[._]/g, " "))}
                  </TableCell>
                  <TableCell className="font-mono text-xs">{recordLabel(entry.resource)}</TableCell>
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
