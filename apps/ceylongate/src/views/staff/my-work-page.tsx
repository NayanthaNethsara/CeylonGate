import { useState } from "react";
import { Link } from "react-router";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { formatColomboDate, formatRelativeDue, padIndex } from "@/lib/format";
import { parkBlockRows, trainStatusRows } from "@/lib/park-status";
import {
  useApproveRefunds,
  useHomeSummary,
  useMarkTaskDone,
  useMe,
  useParkStatus,
  useRefunds,
  useTasks,
  useTrainStatus,
} from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const ROLE_LABELS: Record<string, string> = {
  warden: "Wildlife warden",
  immigration_officer: "Immigration officer",
  railways_supervisor: "Railways supervisor",
  dept_admin: "Department admin",
  platform_admin: "Platform admin",
  auditor: "Auditor",
};

export function MyWorkPage() {
  const [todayLabel] = useState(() => formatColomboDate(new Date().toISOString()));
  const me = useMe().data;
  const staff = me?.staff;
  const isWildlife = staff?.department_id === "wildlife";
  const isRailways = staff?.department_id === "railways";
  const isWarden = staff?.role === "warden";

  const summary = useHomeSummary();
  const tasks = useTasks();
  const blocks = useParkStatus(isWildlife);
  const trains = useTrainStatus(isRailways);
  const refunds = useRefunds(isWarden);
  const approveRefunds = useApproveRefunds();
  const markDone = useMarkTaskDone();

  const openTasks = tasks.data ?? [];
  const team = summary.data?.team ?? [];
  const pendingRefunds = refunds.data ?? [];
  const taskCount = summary.data?.open_tasks ?? openTasks.length;

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={
          staff ? `${staff.department} · ${staff.office} · ${todayLabel}` : "Loading workspace…"
        }
        title={
          taskCount === 0
            ? "All caught up. Nothing waiting for you."
            : `${taskCount} ${taskCount === 1 ? "thing needs" : "things need"} you today.`
        }
      />

      <StatRow
        stats={[
          { value: String(summary.data?.open_tasks ?? 0), label: "Tasks waiting for you" },
          { value: String(summary.data?.bookings_today ?? 0), label: "Bookings today" },
          {
            value: String(summary.data?.decided_by_policy_today ?? 0),
            label: "Decided by policy today",
          },
          {
            value: String(summary.data?.active_closures ?? 0),
            label: "Active closures",
            tone: (summary.data?.active_closures ?? 0) > 0 ? "problem" : "default",
          },
        ]}
      />

      <SectionCard title="Waiting for you" description="Oldest due first">
        {markDone.error && (
          <Alert variant="destructive" className="mb-3">
            <AlertDescription>{markDone.error.message}</AlertDescription>
          </Alert>
        )}
        {openTasks.length > 0 ? (
          <ItemGroup>
            {openTasks.map((task, index) => (
              <Item key={task.id} variant="outline">
                <ItemMedia>
                  <StepIndex>{padIndex(index)}</StepIndex>
                </ItemMedia>
                <ItemContent className="min-w-55">
                  <ItemTitle>{task.title}</ItemTitle>
                  <ItemDescription>{task.detail}</ItemDescription>
                </ItemContent>
                <ItemActions>
                  <span className="text-muted-foreground">{formatRelativeDue(task.due_at)}</span>
                  <Link to={task.link} className={buttonVariants({ variant: "outline" })}>
                    Open
                  </Link>
                  <Button
                    type="button"
                    variant="ghost"
                    disabled={markDone.isPending}
                    onClick={() => markDone.mutate({ id: task.id })}
                  >
                    {markDone.isPending && markDone.variables?.id === task.id ? "Marking…" : "Done"}
                  </Button>
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {tasks.isPending ? "Loading your task inbox…" : "No open tasks assigned to your role."}
          </Note>
        )}
      </SectionCard>

      {isWarden && (pendingRefunds.length > 0 || approveRefunds.isSuccess) && (
        <SectionCard
          title="Closure refunds waiting for warden"
          description="Permit holders who declined the alternative block"
          action={
            pendingRefunds.length > 0 && (
              <Button
                type="button"
                disabled={approveRefunds.isPending}
                onClick={() =>
                  approveRefunds.mutate({
                    refund_ids: pendingRefunds.map((item) => item.refund_id),
                  })
                }
              >
                {approveRefunds.isPending ? "Approving…" : "Approve all refunds"}
              </Button>
            )
          }
        >
          <div id="refunds" className="flex flex-col gap-3">
            {approveRefunds.error && (
              <Alert variant="destructive">
                <AlertDescription>{approveRefunds.error.message}</AlertDescription>
              </Alert>
            )}
            {approveRefunds.isSuccess && (
              <Alert role="status">
                <AlertTitle>Refunds approved</AlertTitle>
                <AlertDescription>
                  All selected closure refunds were approved and recorded.
                </AlertDescription>
              </Alert>
            )}
            <ItemGroup className="gap-2">
              {pendingRefunds.map((refund) => (
                <Item key={refund.refund_id} variant="outline" size="sm">
                  <ItemContent>
                    <ItemTitle>
                      {refund.refund_id} · Permit {refund.permit_no}
                    </ItemTitle>
                    <ItemDescription>{refund.reason}</ItemDescription>
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>
          </div>
        </SectionCard>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        {isWildlife && (
          <SectionCard title="Park status now">
            {blocks.data ? (
              <KeyValueList items={parkBlockRows(blocks.data)} />
            ) : (
              <Note>{blocks.isPending ? "Loading park status…" : "Park status unavailable."}</Note>
            )}
          </SectionCard>
        )}
        {isRailways && (
          <SectionCard title="Train status now">
            {trains.data ? (
              <KeyValueList items={trainStatusRows(trains.data)} />
            ) : (
              <Note>
                {trains.isPending ? "Loading train status…" : "Train status unavailable."}
              </Note>
            )}
          </SectionCard>
        )}
        <SectionCard title="Team on duty" description={staff?.department}>
          {team.length > 0 ? (
            <ItemGroup className="gap-2">
              {team.map((member) => (
                <Item key={`${member.name}-${member.office}`} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{member.name}</ItemTitle>
                    <ItemDescription>
                      {ROLE_LABELS[member.role] ?? member.role} · {member.office}
                    </ItemDescription>
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>
              {summary.isPending
                ? "Loading your team…"
                : "No colleagues active in your department."}
            </Note>
          )}
        </SectionCard>
        <SectionCard title="Notices from admin">
          {(summary.data?.notices.length ?? 0) > 0 ? (
            <ItemGroup className="gap-2">
              {summary.data?.notices.map((notice) => (
                <Item key={notice} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{notice}</ItemTitle>
                    <ItemDescription>Waiting for second approval</ItemDescription>
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>No pending policy notices.</Note>
          )}
        </SectionCard>
      </div>
    </StaffPortal>
  );
}
