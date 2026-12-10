import { useState, type FormEvent } from "react";
import { Loader2Icon } from "lucide-react";
import { Link } from "react-router";
import { SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { ParkBlock } from "@/lib/api";
import { useI18n } from "@/lib/i18n/context";
import { useMe, useParkSlots, useParkStatus, useSetBlockStatus } from "@/lib/queries";
import { ChangeEffectNote } from "@/views/staff/change-effect-note";
import { StaffPortal } from "@/views/staff/staff-portal";

function formatIsoOffset(daysOffset: number): string {
  const date = new Date();
  date.setDate(date.getDate() + daysOffset);
  return date.toISOString().slice(0, 10);
}

export function ParkOperationsPage() {
  const { t, formatDate, formatStatus, localizeApiError } = useI18n();
  const [slotDate, setSlotDate] = useState(() => formatIsoOffset(0));
  const [closingBlock, setClosingBlock] = useState<ParkBlock | null>(null);
  const [closureFromDate, setClosureFromDate] = useState(() => formatIsoOffset(0));
  const [closureToDate, setClosureToDate] = useState(() => formatIsoOffset(2));
  const [closureReason, setClosureReason] = useState(() => t("staff.park.defaultReason"));
  const [statusFeedback, setStatusFeedback] = useState<string | null>(null);

  const me = useMe().data;
  const staff = me?.staff;
  const isWildlife = staff?.department_id === "wildlife";

  const blocks = useParkStatus(isWildlife);
  const slots = useParkSlots(slotDate, isWildlife);
  const setBlockStatus = useSetBlockStatus();

  const blockList = blocks.data ?? [];
  const slotList = slots.data ?? [];

  const closedBlockCount = blockList.filter((block) => block.status === "closed").length;
  const openBlockCount = blockList.length - closedBlockCount;
  const totalJeepsBooked = slotList.reduce(
    (sum, slot) => sum + slot.booked_citizen + slot.booked_partner,
    0,
  );
  const totalCitizenAvailable = slotList.reduce((sum, slot) => sum + slot.available_citizen, 0);

  function formatClosureWindow(block: ParkBlock): string {
    if (!block.closed_from && !block.closed_to) return "—";
    if (block.closed_from && block.closed_to) {
      const fromLabel = formatDate(block.closed_from);
      const toLabel = formatDate(block.closed_to);
      return fromLabel === toLabel
        ? fromLabel
        : t("staff.park.dateRange", { from: fromLabel, to: toLabel });
    }
    const singleDate = block.closed_to ?? block.closed_from;
    return singleDate ? t("staff.park.untilDate", { date: formatDate(singleDate) }) : "—";
  }

  function startCloseBlock(block: ParkBlock) {
    setStatusFeedback(null);
    setClosingBlock(block);
    setClosureFromDate(block.closed_from ?? formatIsoOffset(0));
    setClosureToDate(block.closed_to ?? formatIsoOffset(2));
    setClosureReason(block.reason ?? t("staff.park.defaultReason"));
  }

  function submitCloseBlock(event: FormEvent) {
    event.preventDefault();
    if (!closingBlock) return;
    setStatusFeedback(null);
    setBlockStatus.mutate(
      {
        blockId: closingBlock.block_id,
        status: "closed",
        from_date: closureFromDate,
        to_date: closureToDate,
        reason: closureReason.trim() || null,
      },
      {
        onSuccess: (response) => {
          const affectedSummary = response.affected
            ? t("staff.park.affectedSummary", {
                total: response.affected.total,
                partner: response.affected.partner,
                citizen: response.affected.citizen,
              })
            : "";
          setStatusFeedback(
            t("staff.park.blockUpdated", {
              name: response.block.name,
              status: t(
                response.block.status === "closed" ? "staff.status.closed" : "staff.status.open",
              ),
              affected: affectedSummary,
            }),
          );
          setClosingBlock(null);
        },
      },
    );
  }

  function handleReopenBlock(block: ParkBlock) {
    setStatusFeedback(null);
    if (closingBlock?.block_id === block.block_id) {
      setClosingBlock(null);
    }
    setBlockStatus.mutate(
      { blockId: block.block_id, status: "open" },
      {
        onSuccess: (response) => {
          // Reopening reaches the holders of permits in the closure it ends.
          const told = response.affected?.total
            ? t("staff.park.holdersTold", { total: response.affected.total })
            : "";
          setStatusFeedback(
            t("staff.park.blockUpdated", {
              name: response.block.name,
              status: t(
                response.block.status === "closed" ? "staff.status.closed" : "staff.status.open",
              ),
              affected: told,
            }),
          );
        },
      },
    );
  }

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={staff ? `${staff.department} · ${staff.office}` : t("staff.work.loadingWorkspace")}
        title={t("staff.park.title")}
        description={t("staff.park.description")}
        action={
          <Link to="/staff/updates" className={buttonVariants({ variant: "outline" })}>
            {t("staff.park.aiCommandBox")}
          </Link>
        }
      />

      <StatRow
        stats={[
          {
            value: blocks.data ? `${openBlockCount} / ${blockList.length}` : "—",
            label: t("staff.park.openBlocks"),
          },
          {
            value: String(closedBlockCount),
            label: t("staff.park.closedBlocks"),
            tone: closedBlockCount > 0 ? "problem" : "default",
          },
          { value: String(totalJeepsBooked), label: t("staff.park.jeepsBooked") },
          { value: String(totalCitizenAvailable), label: t("staff.park.citizenQuotaFree") },
        ]}
      />

      {setBlockStatus.error && (
        <Alert variant="destructive">
          <AlertDescription>{localizeApiError(setBlockStatus.error)}</AlertDescription>
        </Alert>
      )}

      {statusFeedback && (
        <Alert role="status">
          <AlertDescription>{statusFeedback}</AlertDescription>
        </Alert>
      )}

      {closingBlock && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">
              {t("staff.park.closeBlockTitle", { name: closingBlock.name })}
            </CardTitle>
          </CardHeader>
          <form onSubmit={submitCloseBlock} className="contents">
            <CardContent className="flex flex-col gap-3">
              <FieldGroup className="grid gap-4 sm:grid-cols-3">
                <Field>
                  <FieldLabel htmlFor="closure-from">{t("staff.park.from")}</FieldLabel>
                  <Input
                    id="closure-from"
                    type="date"
                    required
                    value={closureFromDate}
                    onChange={(event) => {
                      const nextFrom = event.target.value;
                      setClosureFromDate(nextFrom);
                      if (nextFrom && closureToDate && nextFrom > closureToDate) {
                        setClosureToDate(nextFrom);
                      }
                    }}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="closure-to">{t("staff.park.to")}</FieldLabel>
                  <Input
                    id="closure-to"
                    type="date"
                    required
                    min={closureFromDate}
                    value={closureToDate}
                    onChange={(event) => setClosureToDate(event.target.value)}
                  />
                </Field>
                <Field>
                  <FieldLabel htmlFor="closure-reason">{t("staff.park.publicReason")}</FieldLabel>
                  <Input
                    id="closure-reason"
                    required
                    value={closureReason}
                    onChange={(event) => setClosureReason(event.target.value)}
                    placeholder={t("staff.park.defaultReason")}
                  />
                </Field>
              </FieldGroup>
              <ChangeEffectNote
                target={closingBlock.block_id}
                from={closureFromDate}
                to={closureToDate}
              />
            </CardContent>
            <CardFooter className="gap-2">
              <Button type="submit" variant="destructive" disabled={setBlockStatus.isPending}>
                {setBlockStatus.isPending && (
                  <Loader2Icon className="animate-spin" aria-hidden="true" />
                )}
                {t("staff.park.confirmClosure")}
              </Button>
              <Button type="button" variant="outline" onClick={() => setClosingBlock(null)}>
                {t("staff.park.cancel")}
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      <SectionCard
        title={t("staff.park.yalaBlocksTitle")}
        description={t("staff.park.yalaBlocksDesc")}
      >
        {blocks.data ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("staff.park.colBlock")}</TableHead>
                <TableHead>{t("staff.park.colStatus")}</TableHead>
                <TableHead>{t("staff.park.colWindow")}</TableHead>
                <TableHead>{t("staff.park.colReason")}</TableHead>
                <TableHead className="text-right">{t("staff.park.colActions")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {blockList.map((block) => {
                const isClosed = block.status === "closed";
                return (
                  <TableRow key={block.block_id}>
                    <TableCell className="font-medium text-foreground">{block.name}</TableCell>
                    <TableCell>
                      <Badge variant={isClosed ? "destructive" : "secondary"}>
                        <span
                          aria-hidden="true"
                          className={
                            isClosed
                              ? "size-1.5 rounded-full bg-destructive"
                              : "size-1.5 rounded-full bg-success"
                          }
                        />
                        {t(isClosed ? "staff.status.closed" : "staff.status.open")}
                      </Badge>
                    </TableCell>
                    <TableCell>{formatClosureWindow(block)}</TableCell>
                    <TableCell>{block.reason ?? "—"}</TableCell>
                    <TableCell className="text-right">
                      {isClosed ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          disabled={setBlockStatus.isPending}
                          onClick={() => handleReopenBlock(block)}
                        >
                          {t("staff.park.reopen")}
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          size="sm"
                          variant="destructive"
                          disabled={setBlockStatus.isPending}
                          onClick={() => startCloseBlock(block)}
                        >
                          {t("staff.park.closeBlock")}
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        ) : (
          <Note>
            {blocks.isPending
              ? t("staff.work.loadingParkStatus")
              : t("staff.work.parkStatusUnavailable")}
          </Note>
        )}
      </SectionCard>

      <SectionCard
        title={t("staff.park.slotsTitle")}
        description={t("staff.park.slotsDesc")}
        action={
          <Input
            type="date"
            aria-label={t("staff.park.slotDateAria")}
            value={slotDate}
            onChange={(event) => event.target.value && setSlotDate(event.target.value)}
            className="w-auto"
          />
        }
      >
        {slotList.length > 0 ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("staff.park.colBlock")}</TableHead>
                <TableHead>{t("staff.park.colSession")}</TableHead>
                <TableHead>{t("staff.park.colStatus")}</TableHead>
                <TableHead>{t("staff.park.colCitizenAvail")}</TableHead>
                <TableHead>{t("staff.park.colPartnerAvail")}</TableHead>
                <TableHead>{t("staff.park.colBookedCap")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {slotList.map((slot) => (
                <TableRow key={slot.slot_id}>
                  <TableCell className="text-foreground">{slot.block_name}</TableCell>
                  <TableCell>{formatStatus(slot.session)}</TableCell>
                  <TableCell>
                    <Badge variant={slot.block_status === "closed" ? "destructive" : "secondary"}>
                      <span
                        aria-hidden="true"
                        className={
                          slot.block_status === "closed"
                            ? "size-1.5 rounded-full bg-destructive"
                            : "size-1.5 rounded-full bg-success"
                        }
                      />
                      {t(
                        slot.block_status === "closed"
                          ? "staff.status.closed"
                          : "staff.status.open",
                      )}
                    </Badge>
                  </TableCell>
                  <TableCell className="tabular-nums">
                    {slot.available_citizen}
                    <span className="ml-1.5 text-xs text-muted-foreground">
                      {t("staff.park.citizenHeld", { count: slot.citizen_quota })}
                    </span>
                  </TableCell>
                  <TableCell className="tabular-nums">{slot.available_partner}</TableCell>
                  <TableCell className="tabular-nums">
                    {slot.booked_citizen + slot.booked_partner} / {slot.capacity}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        ) : (
          <Note>{slots.isPending ? t("staff.park.loadingSlots") : t("staff.park.noSlots")}</Note>
        )}
      </SectionCard>
    </StaffPortal>
  );
}
