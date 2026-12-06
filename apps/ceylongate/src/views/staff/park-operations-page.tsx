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
import { formatColomboDate } from "@/lib/format";
import { useMe, useParkSlots, useParkStatus, useSetBlockStatus } from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

function formatIsoOffset(daysOffset: number): string {
  const date = new Date();
  date.setDate(date.getDate() + daysOffset);
  return date.toISOString().slice(0, 10);
}

function formatClosureWindow(block: ParkBlock): string {
  if (!block.closed_from && !block.closed_to) return "—";
  if (block.closed_from && block.closed_to) {
    const fromLabel = formatColomboDate(block.closed_from);
    const toLabel = formatColomboDate(block.closed_to);
    return fromLabel === toLabel ? fromLabel : `${fromLabel} to ${toLabel}`;
  }
  const singleDate = block.closed_to ?? block.closed_from;
  return singleDate ? `Until ${formatColomboDate(singleDate)}` : "—";
}

export function ParkOperationsPage() {
  const [slotDate, setSlotDate] = useState(() => formatIsoOffset(0));
  const [closingBlock, setClosingBlock] = useState<ParkBlock | null>(null);
  const [closureFromDate, setClosureFromDate] = useState(() => formatIsoOffset(0));
  const [closureToDate, setClosureToDate] = useState(() => formatIsoOffset(2));
  const [closureReason, setClosureReason] = useState("Flooding");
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

  function startCloseBlock(block: ParkBlock) {
    setStatusFeedback(null);
    setClosingBlock(block);
    setClosureFromDate(block.closed_from ?? formatIsoOffset(0));
    setClosureToDate(block.closed_to ?? formatIsoOffset(2));
    setClosureReason(block.reason ?? "Flooding");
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
            ? ` (${response.affected.total} permits affected: ${response.affected.partner} partner, ${response.affected.citizen} citizen)`
            : "";
          setStatusFeedback(
            `${response.block.name} is now ${response.block.status}${affectedSummary}.`,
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
          setStatusFeedback(`${response.block.name} is now ${response.block.status}.`);
        },
      },
    );
  }

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={staff ? `${staff.department} · ${staff.office}` : "Loading workspace…"}
        title="Yala park operations"
        description="Manage block closures directly and monitor daily safari jeep capacity."
        action={
          <Link to="/staff/command" className={buttonVariants({ variant: "outline" })}>
            AI Command Box
          </Link>
        }
      />

      <StatRow
        stats={[
          {
            value: blocks.data ? `${openBlockCount} / ${blockList.length}` : "—",
            label: "Open blocks",
          },
          {
            value: String(closedBlockCount),
            label: "Closed blocks",
            tone: closedBlockCount > 0 ? "problem" : "default",
          },
          { value: String(totalJeepsBooked), label: "Jeeps booked" },
          { value: String(totalCitizenAvailable), label: "Citizen quota free" },
        ]}
      />

      {setBlockStatus.error && (
        <Alert variant="destructive">
          <AlertDescription>{setBlockStatus.error.message}</AlertDescription>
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
            <CardTitle className="text-base">Close {closingBlock.name}</CardTitle>
          </CardHeader>
          <form onSubmit={submitCloseBlock} className="contents">
            <CardContent>
              <FieldGroup className="grid gap-4 sm:grid-cols-3">
                <Field>
                  <FieldLabel htmlFor="closure-from">From</FieldLabel>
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
                  <FieldLabel htmlFor="closure-to">To</FieldLabel>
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
                  <FieldLabel htmlFor="closure-reason">Public reason</FieldLabel>
                  <Input
                    id="closure-reason"
                    value={closureReason}
                    onChange={(event) => setClosureReason(event.target.value)}
                    placeholder="Flooding"
                  />
                </Field>
              </FieldGroup>
            </CardContent>
            <CardFooter className="gap-2">
              <Button type="submit" variant="destructive" disabled={setBlockStatus.isPending}>
                {setBlockStatus.isPending && (
                  <Loader2Icon className="animate-spin" aria-hidden="true" />
                )}
                Confirm closure
              </Button>
              <Button type="button" variant="outline" onClick={() => setClosingBlock(null)}>
                Cancel
              </Button>
            </CardFooter>
          </form>
        </Card>
      )}

      <SectionCard
        title="Yala blocks"
        description="Live block access status. Changes publish immediately to citizens and partners."
      >
        {blocks.data ? (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Block</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Closure window</TableHead>
                <TableHead>Public reason</TableHead>
                <TableHead className="text-right">Actions</TableHead>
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
                        {block.status}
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
                          Reopen
                        </Button>
                      ) : (
                        <Button
                          type="button"
                          size="sm"
                          variant="destructive"
                          disabled={setBlockStatus.isPending}
                          onClick={() => startCloseBlock(block)}
                        >
                          Close block
                        </Button>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        ) : (
          <Note>{blocks.isPending ? "Loading park status…" : "Park status unavailable."}</Note>
        )}
      </SectionCard>

      <SectionCard
        title="Safari slots & jeep capacity · Yala"
        description="Citizen 30% quota and partner availability"
        action={
          <Input
            type="date"
            aria-label="Slot date"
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
                <TableHead>Block</TableHead>
                <TableHead>Session</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Citizen avail</TableHead>
                <TableHead>Partner avail</TableHead>
                <TableHead>Booked / cap</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {slotList.map((slot) => (
                <TableRow key={slot.slot_id}>
                  <TableCell className="text-foreground">{slot.block_name}</TableCell>
                  <TableCell className="capitalize">{slot.session}</TableCell>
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
                      {slot.block_status}
                    </Badge>
                  </TableCell>
                  <TableCell className="tabular-nums">
                    {slot.available_citizen} / {slot.citizen_quota}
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
          <Note>
            {slots.isPending
              ? "Loading Yala safari slots…"
              : "No safari slots found for this date."}
          </Note>
        )}
      </SectionCard>
    </StaffPortal>
  );
}
