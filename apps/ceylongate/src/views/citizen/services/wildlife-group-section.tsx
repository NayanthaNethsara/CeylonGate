import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { SendIcon } from "lucide-react";
import { SectionCard } from "@/components/section-card";
import { Eyebrow, Note } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { colomboDateInput } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import {
  useCitizenGroupRequests,
  useCitizenParkBlocks,
  useCitizenParks,
  useReplyGroupSafariRequest,
  useSubmitGroupSafariRequest,
} from "@/lib/queries";

const START_TIMES = ["06:00", "06:30", "07:00", "07:30", "14:00", "14:30"];

export function WildlifeGroupSection() {
  const { t, formatDateTime, formatStatus, localizeApiError } = useI18n();
  const parks = useCitizenParks();
  const groupRequests = useCitizenGroupRequests();
  const submitGroup = useSubmitGroupSafariRequest();
  const replyGroup = useReplyGroupSafariRequest();

  const [park, setPark] = useState("yala");
  const [blockDraft, setBlockDraft] = useState("yala-b1");
  const [dateDraft, setDateDraft] = useState(() => colomboDateInput(1));
  const [jeepsDraft, setJeepsDraft] = useState("3");
  const [startTimeDraft, setStartTimeDraft] = useState("06:00");
  const [submittedTaskId, setSubmittedTaskId] = useState<string | null>(null);
  const [replyNotice, setReplyNotice] = useState<string | null>(null);

  const blocksQuery = useCitizenParkBlocks(park);
  const blocks = blocksQuery.data ?? [];
  const effectiveBlockId = blocks.some((item) => item.block_id === blockDraft)
    ? blockDraft
    : (blocks[0]?.block_id ?? blockDraft);

  const parkItems = (parks.data ?? []).map((item) => ({
    value: item.park_id,
    label: `${item.name} (${item.district})`,
  }));
  const fallbackParkItems =
    parkItems.length > 0 ? parkItems : [{ value: "yala", label: "Yala National Park" }];

  const blockItems = blocks.map((item) => ({
    value: item.block_id,
    label: `${item.name} · ${formatStatus(item.status)}`,
  }));
  const fallbackBlockItems =
    blockItems.length > 0 ? blockItems : [{ value: effectiveBlockId, label: effectiveBlockId }];

  const startTimeItems = START_TIMES.map((time) => ({ value: time, label: time }));

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmittedTaskId(null);
    setReplyNotice(null);
    const jeeps = Math.min(40, Math.max(1, Number(jeepsDraft) || 1));
    submitGroup.mutate(
      {
        block_id: effectiveBlockId,
        date: dateDraft,
        jeeps,
        preferred_start: startTimeDraft,
      },
      {
        onSuccess: (result) => {
          if (result.task_id) {
            setSubmittedTaskId(result.task_id);
          }
        },
      },
    );
  }

  function handleReply(taskId: string, accept: boolean) {
    setReplyNotice(null);
    replyGroup.mutate(
      { taskId, accept },
      {
        onSuccess: () => {
          setReplyNotice(
            accept
              ? t("wildlife.group.replyAccepted", { taskId })
              : t("wildlife.group.replyDeclined", { taskId }),
          );
        },
      },
    );
  }

  return (
    <div className="flex flex-col gap-5">
      {submitGroup.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(submitGroup.error)}</AlertDescription>
        </Alert>
      )}

      {submittedTaskId && (
        <Alert role="status">
          <AlertTitle className="font-mono text-primary">
            {t("wildlife.group.submittedTitle", { taskId: submittedTaskId })}
          </AlertTitle>
          <AlertDescription>{t("wildlife.group.submittedBody")}</AlertDescription>
        </Alert>
      )}

      {replyGroup.error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{localizeApiError(replyGroup.error)}</AlertDescription>
        </Alert>
      )}

      {replyNotice && (
        <Alert role="status">
          <AlertTitle className="text-primary">{t("wildlife.group.replySuccessTitle")}</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
            <span>{replyNotice}</span>
            <Link
              to="/citizen/bookings"
              className={buttonVariants({ variant: "outline", size: "sm" })}
            >
              {t("book.viewInBookings")}
            </Link>
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="text-base">{t("wildlife.group.title")}</CardTitle>
          <CardDescription>{t("wildlife.group.description")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={handleSubmit}
            aria-label={t("wildlife.group.title")}
            className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6 lg:items-end"
          >
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="group-park">{t("book.parkLabel")}</Label>
              <Select
                items={fallbackParkItems}
                value={park}
                onValueChange={(next) => next && setPark(next)}
              >
                <SelectTrigger id="group-park" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {fallbackParkItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="group-block">{t("wildlife.group.blockLabel")}</Label>
              <Select
                items={fallbackBlockItems}
                value={effectiveBlockId}
                onValueChange={(next) => next && setBlockDraft(next)}
              >
                <SelectTrigger id="group-block" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {fallbackBlockItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="group-date">{t("book.safariDateLabel")}</Label>
              <Input
                id="group-date"
                name="date"
                type="date"
                required
                value={dateDraft}
                onChange={(event) => setDateDraft(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="group-jeeps">{t("wildlife.group.jeepsLabel")}</Label>
              <Input
                id="group-jeeps"
                name="jeeps"
                type="number"
                min={1}
                max={40}
                required
                value={jeepsDraft}
                onChange={(event) => setJeepsDraft(event.target.value)}
              />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="group-start">{t("wildlife.group.startTimeLabel")}</Label>
              <Select
                items={startTimeItems}
                value={startTimeDraft}
                onValueChange={(next) => next && setStartTimeDraft(next)}
              >
                <SelectTrigger id="group-start" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {startTimeItems.map((item) => (
                    <SelectItem key={item.value} value={item.value}>
                      {item.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <Button type="submit" disabled={submitGroup.isPending}>
              <SendIcon aria-hidden="true" />
              {submitGroup.isPending ? t("wildlife.group.submitting") : t("wildlife.group.submit")}
            </Button>
          </form>
        </CardContent>
      </Card>

      <SectionCard title={t("wildlife.group.listTitle")}>
        <div className="flex flex-col gap-3">
          {groupRequests.isPending ? (
            <Note>{t("wildlife.group.loading")}</Note>
          ) : groupRequests.isError ? (
            <Alert variant="destructive" role="alert">
              <AlertDescription>{localizeApiError(groupRequests.error)}</AlertDescription>
            </Alert>
          ) : (groupRequests.data?.length ?? 0) === 0 ? (
            <Note>{t("wildlife.group.empty")}</Note>
          ) : (
            groupRequests.data?.map((req) => {
              const needsReply = req.state === "input-required";
              const isRejectedOrFailed = req.state === "rejected" || req.state === "failed";
              const isReplyingThis =
                replyGroup.isPending && replyGroup.variables?.taskId === req.task_id;
              return (
                <div
                  key={req.task_id}
                  className="flex flex-col gap-2 border-b border-border/60 pb-3 last:border-b-0 last:pb-0"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <Eyebrow className="font-mono">{req.task_id}</Eyebrow>
                      <Badge
                        variant={
                          isRejectedOrFailed ? "destructive" : needsReply ? "default" : "secondary"
                        }
                      >
                        {formatStatus(req.state)}
                      </Badge>
                    </div>
                    {req.created_at && (
                      <span className="font-mono text-xs text-muted-foreground">
                        {formatDateTime(req.created_at)}
                      </span>
                    )}
                  </div>
                  {req.status_message && (
                    <p className="text-sm text-foreground">{req.status_message}</p>
                  )}
                  {req.start_time && needsReply && (
                    <p className="text-xs font-medium text-primary">
                      {t("wildlife.group.counterOffer", { time: req.start_time })}
                    </p>
                  )}
                  {req.permit_nos.length > 0 && (
                    <p className="font-mono text-xs text-foreground">
                      {t("wildlife.group.permitsIssued", { permits: req.permit_nos.join(", ") })}
                    </p>
                  )}
                  {needsReply && (
                    <div className="flex flex-wrap gap-2 pt-1">
                      <Button
                        type="button"
                        size="sm"
                        disabled={replyGroup.isPending}
                        onClick={() => handleReply(req.task_id, true)}
                      >
                        {isReplyingThis
                          ? t("wildlife.group.replying")
                          : t("wildlife.group.acceptOffer")}
                      </Button>
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        disabled={replyGroup.isPending}
                        onClick={() => handleReply(req.task_id, false)}
                      >
                        {t("wildlife.group.declineOffer")}
                      </Button>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </SectionCard>
    </div>
  );
}
