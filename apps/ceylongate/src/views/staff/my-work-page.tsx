import { useState } from "react";
import { Link } from "react-router";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { StatRow } from "@/components/stat-row";
import { Note, PageHeader, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Field, FieldError, FieldLabel } from "@/components/ui/field";
import { Textarea } from "@/components/ui/textarea";
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { formatRelativeDue, padIndex } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { HomeStatKey } from "@/lib/api/staff";
import type { TranslationKey } from "@/lib/i18n/types";
import { parkBlockRows, trainStatusRows } from "@/lib/park-status";
import {
  useApproveRefunds,
  useHomeSummary,
  useMarkTaskDone,
  useMe,
  useParkStatus,
  useRefunds,
  useRejectRefunds,
  useTasks,
  useTrainStatus,
} from "@/lib/queries";
import { StaffPortal } from "@/views/staff/staff-portal";

const ROLE_LABEL_KEYS: Record<string, TranslationKey> = {
  warden: "staff.roles.warden",
  immigration_officer: "staff.roles.immigration_officer",
  railways_supervisor: "staff.roles.railways_supervisor",
  dept_admin: "staff.roles.dept_admin",
  platform_admin: "staff.roles.platform_admin",
  auditor: "staff.roles.auditor",
};

/** Labels for the figures the portal picks for each role. */
const STAT_LABELS: Record<HomeStatKey, TranslationKey> = {
  tasks_waiting: "staff.work.tasksWaiting",
  bookings_today: "staff.work.bookingsToday",
  active_closures: "staff.work.activeClosures",
  refunds_pending: "staff.work.stat.refundsPending",
  runs_disrupted_today: "staff.work.stat.runsDisrupted",
  capacity_suggestions: "staff.work.stat.capacitySuggestions",
  cases_waiting: "staff.work.stat.casesWaiting",
  decided_by_policy: "staff.work.decidedByPolicy",
  cases_overdue: "staff.work.stat.casesOverdue",
  partner_applications: "staff.work.stat.partnerApplications",
  policy_changes: "staff.work.stat.policyChanges",
};

export function MyWorkPage() {
  const { t, formatDate, localizeApiError } = useI18n();
  const [todayIso] = useState(() => new Date().toISOString());
  const todayLabel = formatDate(todayIso);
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
  const rejectRefunds = useRejectRefunds();
  const [rejecting, setRejecting] = useState<string | null>(null);
  const [rejectNote, setRejectNote] = useState("");
  const rejectNoteValid = rejectNote.trim().length >= 5;

  function startReject(refundId: string) {
    setRejecting(refundId);
    setRejectNote("");
    rejectRefunds.reset();
  }

  function submitReject(refundId: string) {
    if (!rejectNoteValid) return;
    rejectRefunds.mutate(
      { refund_ids: [refundId], note: rejectNote.trim() },
      { onSuccess: () => setRejecting(null) },
    );
  }
  const markDone = useMarkTaskDone();

  const openTasks = tasks.data ?? [];
  const team = summary.data?.team ?? [];
  const pendingRefunds = refunds.data ?? [];
  const taskCount = summary.data?.open_tasks ?? openTasks.length;

  return (
    <StaffPortal>
      <PageHeader
        eyebrow={
          staff
            ? `${staff.department} · ${staff.office} · ${todayLabel}`
            : t("staff.work.loadingWorkspace")
        }
        title={
          taskCount === 0
            ? t("staff.work.caughtUp")
            : t(taskCount === 1 ? "staff.work.needSingular" : "staff.work.needPlural", {
                count: taskCount,
              })
        }
      />

      <StatRow
        stats={(summary.data?.stats ?? [{ key: "tasks_waiting", value: 0, problem: false }]).map(
          (stat) => ({
            value: String(stat.value),
            label: t(STAT_LABELS[stat.key]),
            tone: stat.problem ? "problem" : "default",
          }),
        )}
      />

      <SectionCard
        title={t("staff.work.waitingTitle")}
        description={t("staff.work.oldestDueFirst")}
      >
        {markDone.error && (
          <Alert variant="destructive" className="mb-3">
            <AlertDescription>{localizeApiError(markDone.error)}</AlertDescription>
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
                    {t("staff.work.open")}
                  </Link>
                  {task.dismissible && (
                    <Button
                      type="button"
                      variant="ghost"
                      disabled={markDone.isPending}
                      onClick={() => markDone.mutate({ id: task.id })}
                    >
                      {markDone.isPending && markDone.variables?.id === task.id
                        ? t("staff.work.marking")
                        : t("staff.work.done")}
                    </Button>
                  )}
                </ItemActions>
              </Item>
            ))}
          </ItemGroup>
        ) : (
          <Note>
            {tasks.isPending ? t("staff.work.loadingInbox") : t("staff.work.noOpenTasks")}
          </Note>
        )}
      </SectionCard>

      {isWarden &&
        (pendingRefunds.length > 0 || approveRefunds.isSuccess || rejectRefunds.isSuccess) && (
          <SectionCard
            title={t("staff.work.refundsTitle")}
            description={t("staff.work.refundsDescription")}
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
                  {approveRefunds.isPending
                    ? t("staff.work.approving")
                    : t("staff.work.approveAllRefunds")}
                </Button>
              )
            }
          >
            <div id="refunds" className="flex flex-col gap-3">
              {approveRefunds.error && (
                <Alert variant="destructive">
                  <AlertDescription>{localizeApiError(approveRefunds.error)}</AlertDescription>
                </Alert>
              )}
              {approveRefunds.isSuccess && (
                <Alert role="status">
                  <AlertTitle>{t("staff.work.refundsApprovedTitle")}</AlertTitle>
                  <AlertDescription>{t("staff.work.refundsApprovedBody")}</AlertDescription>
                </Alert>
              )}
              {rejectRefunds.isSuccess && (
                <Alert role="status">
                  <AlertTitle>{t("staff.work.refundRejectedTitle")}</AlertTitle>
                  <AlertDescription>{t("staff.work.refundRejectedBody")}</AlertDescription>
                </Alert>
              )}
              <ItemGroup className="gap-2">
                {pendingRefunds.map((refund) => (
                  <Item key={refund.refund_id} variant="outline" size="sm">
                    <ItemContent>
                      <ItemTitle>
                        {t("staff.work.permitItem", {
                          refundId: refund.refund_id,
                          permitNo: refund.permit_no,
                        })}
                      </ItemTitle>
                      <ItemDescription>{refund.reason}</ItemDescription>
                      {rejecting === refund.refund_id && (
                        <form
                          className="mt-2 flex flex-col gap-2"
                          onSubmit={(event) => {
                            event.preventDefault();
                            submitReject(refund.refund_id);
                          }}
                        >
                          <Field data-invalid={rejectNote.length > 0 && !rejectNoteValid}>
                            <FieldLabel htmlFor={`reject-${refund.refund_id}`}>
                              {t("staff.work.rejectReasonLabel")}
                            </FieldLabel>
                            <Textarea
                              id={`reject-${refund.refund_id}`}
                              value={rejectNote}
                              onChange={(event) => setRejectNote(event.target.value)}
                              placeholder={t("staff.work.rejectReasonPlaceholder")}
                              maxLength={500}
                              required
                              aria-invalid={rejectNote.length > 0 && !rejectNoteValid}
                            />
                            {rejectRefunds.error && (
                              <FieldError>{localizeApiError(rejectRefunds.error)}</FieldError>
                            )}
                          </Field>
                          <div className="flex gap-2">
                            <Button
                              type="submit"
                              variant="destructive"
                              size="sm"
                              disabled={!rejectNoteValid || rejectRefunds.isPending}
                            >
                              {rejectRefunds.isPending
                                ? t("staff.work.rejecting")
                                : t("staff.work.confirmReject")}
                            </Button>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              onClick={() => setRejecting(null)}
                            >
                              {t("staff.park.cancel")}
                            </Button>
                          </div>
                        </form>
                      )}
                    </ItemContent>
                    {rejecting !== refund.refund_id && (
                      <ItemActions>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={() => startReject(refund.refund_id)}
                        >
                          {t("staff.work.rejectRefund")}
                        </Button>
                      </ItemActions>
                    )}
                  </Item>
                ))}
              </ItemGroup>
            </div>
          </SectionCard>
        )}

      <div className="grid gap-4 md:grid-cols-2">
        {isWildlife && (
          <SectionCard title={t("staff.work.parkStatusNow")}>
            {blocks.data ? (
              <KeyValueList items={parkBlockRows(blocks.data, t)} />
            ) : (
              <Note>
                {blocks.isPending
                  ? t("staff.work.loadingParkStatus")
                  : t("staff.work.parkStatusUnavailable")}
              </Note>
            )}
          </SectionCard>
        )}
        {isRailways && (
          <SectionCard title={t("staff.work.trainStatusNow")}>
            {trains.data ? (
              <KeyValueList items={trainStatusRows(trains.data, t)} />
            ) : (
              <Note>
                {trains.isPending
                  ? t("staff.work.loadingTrainStatus")
                  : t("staff.work.trainStatusUnavailable")}
              </Note>
            )}
          </SectionCard>
        )}
        <SectionCard title={t("staff.work.teamOnDuty")} description={staff?.department}>
          {team.length > 0 ? (
            <ItemGroup className="gap-2">
              {team.map((member) => {
                const roleKey = ROLE_LABEL_KEYS[member.role];
                return (
                  <Item key={`${member.name}-${member.office}`} variant="muted" size="sm">
                    <ItemContent>
                      <ItemTitle>{member.name}</ItemTitle>
                      <ItemDescription>
                        {roleKey ? t(roleKey) : member.role} · {member.office}
                      </ItemDescription>
                    </ItemContent>
                  </Item>
                );
              })}
            </ItemGroup>
          ) : (
            <Note>
              {summary.isPending ? t("staff.work.loadingTeam") : t("staff.work.noColleagues")}
            </Note>
          )}
        </SectionCard>
        <SectionCard title={t("staff.work.noticesFromAdmin")}>
          {(summary.data?.notices.length ?? 0) > 0 ? (
            <ItemGroup className="gap-2">
              {summary.data?.notices.map((notice) => (
                <Item key={notice} variant="muted" size="sm">
                  <ItemContent>
                    <ItemTitle>{notice}</ItemTitle>
                    <ItemDescription>{t("staff.work.waitingSecondApproval")}</ItemDescription>
                  </ItemContent>
                </Item>
              ))}
            </ItemGroup>
          ) : (
            <Note>{t("staff.work.noPendingNotices")}</Note>
          )}
        </SectionCard>
      </div>
    </StaffPortal>
  );
}
