import { useState } from "react";
import {
  BuildingIcon,
  CogIcon,
  DownloadIcon,
  LandmarkIcon,
  MailIcon,
  SmartphoneIcon,
  UserIcon,
  type LucideIcon,
} from "lucide-react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { DataLogActorFilter, DataLogEntry } from "@/lib/api/citizen";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import {
  useCitizenConsents,
  useCitizenNotifications,
  useDataLog,
  useDownloadCitizenExport,
  useWithdrawAllConsents,
  useForgetCitizenAssistant,
  useWithdrawConsent,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

const ACTOR_ICON: Record<DataLogEntry["actor_kind"], LucideIcon> = {
  you: UserIcon,
  business: BuildingIcon,
  officer: LandmarkIcon,
  system: CogIcon,
};

const DEPARTMENT_KEY: Record<DataLogEntry["department"], TranslationKey> = {
  railways: "services.railways.department",
  wildlife: "services.wildlife.department",
  immigration: "privacy.log.deptImmigration",
  ceylongate: "privacy.log.deptCeylonGate",
};

const CONSENT_CODES = new Set(["CONSENT_REQUIRED", "CONSENT_INVALID", "CONSENT_EXCEEDED"]);

/** Groups entries by Colombo calendar day, keeping newest first. */
function groupByDay(entries: DataLogEntry[], formatDate: (iso: string) => string) {
  const groups: { day: string; entries: DataLogEntry[] }[] = [];
  for (const entry of entries) {
    const day = formatDate(entry.ts);
    const last = groups.at(-1);
    if (last && last.day === day) last.entries.push(entry);
    else groups.push({ day, entries: [entry] });
  }
  return groups;
}

function StatCell({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col gap-1 bg-card px-4 py-3">
      <span className="text-xs text-muted-foreground">{label}</span>
      <span className="text-lg font-semibold tabular-nums">{value}</span>
    </div>
  );
}

function ActivityLog() {
  const { t, formatDate, formatTime, formatAction } = useI18n();
  const [actor, setActor] = useState<DataLogActorFilter>("all");
  const log = useDataLog(actor);
  const entries = log.data?.pages.flatMap((page) => page.entries) ?? [];

  function actorLabel(entry: DataLogEntry) {
    if (entry.actor_kind === "you") return t("privacy.log.byYou");
    if (entry.actor_kind === "business")
      return entry.actor_name ?? t("privacy.log.byBusinessUnknown");
    if (entry.actor_kind === "officer") return t("privacy.log.byOfficer");
    return t("privacy.log.bySystem");
  }

  return (
    <SectionCard
      title={t("privacy.dataLogTitle")}
      description={t("privacy.log.description")}
      contentClassName="flex flex-col gap-3"
    >
      <ChoiceToggle<DataLogActorFilter>
        label={t("privacy.log.filterLabel")}
        value={actor}
        onChange={setActor}
        choices={[
          { value: "all", label: t("privacy.log.filterAll") },
          { value: "you", label: t("privacy.log.filterYou") },
          { value: "business", label: t("privacy.log.filterBusiness") },
          { value: "government", label: t("privacy.log.filterGovernment") },
        ]}
      />

      <div
        className="max-h-[60vh] overflow-y-auto overscroll-contain border border-border/60 lg:max-h-[calc(100dvh-22rem)] lg:min-h-80"
        tabIndex={0}
        aria-label={t("privacy.dataLogTitle")}
      >
        {log.isPending ? (
          <Note className="p-4">{t("privacy.loadingDataLog")}</Note>
        ) : entries.length === 0 ? (
          <Note className="p-4">{t("privacy.emptyDataLog")}</Note>
        ) : (
          <>
            {groupByDay(entries, formatDate).map((group) => (
              <section key={group.day} aria-label={group.day}>
                <h3 className="sticky top-0 z-10 border-b border-border/60 bg-muted px-4 py-1.5 text-[11px] font-medium text-muted-foreground">
                  {group.day}
                </h3>
                <ul className="divide-y divide-border/60">
                  {group.entries.map((entry) => {
                    const Icon = ACTOR_ICON[entry.actor_kind] ?? CogIcon;
                    const refused = entry.outcome === "refused";
                    return (
                      <li key={entry.seq} className="flex gap-3 px-4 py-3">
                        <Icon
                          className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                          aria-hidden="true"
                        />
                        <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <div className="flex items-baseline justify-between gap-3">
                            <p className="text-sm font-medium text-foreground">
                              {formatAction(entry.action, entry.what)}
                            </p>
                            <time
                              dateTime={entry.ts}
                              className="shrink-0 font-mono text-[11px] text-muted-foreground"
                            >
                              {formatTime(entry.ts)}
                            </time>
                          </div>
                          <p className="text-xs text-muted-foreground">
                            {t("privacy.log.by", { actor: actorLabel(entry) })} ·{" "}
                            {t(DEPARTMENT_KEY[entry.department])}
                            {entry.reference && (
                              <>
                                {" · "}
                                <span className="font-mono">{entry.reference}</span>
                              </>
                            )}
                          </p>
                          {refused && (
                            <Badge variant="destructive" className="mt-1 self-start">
                              {entry.refusal_code && CONSENT_CODES.has(entry.refusal_code)
                                ? t("privacy.log.blockedNoConsent")
                                : t("privacy.log.blocked")}
                            </Badge>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              </section>
            ))}
            <div className="border-t border-border/60 p-3 text-center">
              {log.hasNextPage ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={log.isFetchingNextPage}
                  onClick={() => void log.fetchNextPage()}
                >
                  {log.isFetchingNextPage
                    ? t("privacy.log.loadingOlder")
                    : t("privacy.log.loadOlder")}
                </Button>
              ) : (
                <span className="text-xs text-muted-foreground">{t("privacy.log.end")}</span>
              )}
            </div>
          </>
        )}
      </div>
    </SectionCard>
  );
}

export function PrivacyPage() {
  const { t, formatDate, formatDateTime, formatStatus, localizeApiError } = useI18n();
  const consents = useCitizenConsents();
  const notifications = useCitizenNotifications();
  const latest = useDataLog("all");
  const withdrawConsent = useWithdrawConsent();
  const withdrawAll = useWithdrawAllConsents();
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);
  const downloadExport = useDownloadCitizenExport();
  const forget = useForgetCitizenAssistant();
  const [confirmForget, setConfirmForget] = useState(false);

  const allConsents = consents.data ?? [];
  const activeConsents = allConsents.filter((consent) => consent.status === "in_use");
  const lastEntry = latest.data?.pages[0]?.entries[0];

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow={t("privacy.eyebrow")}
          title={t("privacy.title")}
          description={t("privacy.description")}
        />

        <div className="grid gap-px border border-border/60 bg-border/60 sm:grid-cols-3">
          <StatCell
            label={t("privacy.stat.businesses")}
            value={consents.isPending ? "—" : String(activeConsents.length)}
          />
          <StatCell
            label={t("privacy.stat.lastActivity")}
            value={lastEntry ? formatDateTime(lastEntry.ts) : t("privacy.stat.none")}
          />
          <StatCell
            label={t("privacy.stat.notices")}
            value={notifications.isPending ? "—" : String(notifications.data?.length ?? 0)}
          />
        </div>

        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1fr)_400px]">
          <ActivityLog />

          <aside className="flex min-w-0 flex-col gap-5">
            <SectionCard
              title={t("privacy.consentsTitle")}
              description={t("privacy.consentsDescription")}
            >
              <div id="consents" className="flex flex-col gap-3">
                {(withdrawConsent.error ?? withdrawAll.error) && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>
                      {localizeApiError(withdrawConsent.error ?? withdrawAll.error)}
                    </AlertDescription>
                  </Alert>
                )}
                {allConsents.length > 0 ? (
                  <ul className="flex max-h-[40vh] flex-col divide-y divide-border/60 overflow-y-auto overscroll-contain">
                    {allConsents.map((consent) => (
                      <li key={consent.id} className="flex flex-col gap-1.5 py-3 first:pt-0">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-foreground">
                            {consent.partner_name}
                          </span>
                          <Badge variant={consent.status === "in_use" ? "secondary" : "outline"}>
                            {formatStatus(consent.status)}
                          </Badge>
                        </div>
                        {consent.purpose && (
                          <p className="text-[13px] text-foreground">{consent.purpose}</p>
                        )}
                        <p className="text-xs text-muted-foreground">
                          {t("privacy.consentCanUse", { items: consent.items.join(", ") })}
                        </p>
                        <p className="text-[11px] text-muted-foreground">
                          {t("privacy.consentGranted", { date: formatDate(consent.created_at) })}
                        </p>
                        {consent.status === "in_use" && (
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="mt-1 self-start"
                            disabled={withdrawConsent.isPending}
                            onClick={() => withdrawConsent.mutate({ id: consent.id })}
                          >
                            {t("privacy.withdraw")}
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <Note>
                    {consents.isPending ? t("privacy.loadingConsents") : t("privacy.emptyConsents")}
                  </Note>
                )}
                {activeConsents.length > 1 && (
                  <div className="flex flex-wrap items-center gap-2 border-t border-border/60 pt-3">
                    {confirmRevokeAll ? (
                      <>
                        <Button
                          type="button"
                          variant="destructive"
                          size="sm"
                          disabled={withdrawAll.isPending}
                          onClick={() =>
                            withdrawAll.mutate(undefined, {
                              onSuccess: () => setConfirmRevokeAll(false),
                            })
                          }
                        >
                          {withdrawAll.isPending
                            ? t("privacy.revoking")
                            : t("privacy.confirmRevokeAll", { count: activeConsents.length })}
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          disabled={withdrawAll.isPending}
                          onClick={() => setConfirmRevokeAll(false)}
                        >
                          {t("common.cancel")}
                        </Button>
                      </>
                    ) : (
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        onClick={() => setConfirmRevokeAll(true)}
                      >
                        {t("privacy.revokeAll")}
                      </Button>
                    )}
                  </div>
                )}
              </div>
            </SectionCard>

            <SectionCard
              title={t("privacy.export.title")}
              description={t("privacy.export.description")}
            >
              <div className="flex flex-col gap-3">
                {downloadExport.error && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>{localizeApiError(downloadExport.error)}</AlertDescription>
                  </Alert>
                )}
                {downloadExport.isSuccess && (
                  <Alert role="status">
                    <AlertDescription>{t("privacy.export.done")}</AlertDescription>
                  </Alert>
                )}
                <div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={downloadExport.isPending}
                    onClick={() => downloadExport.mutate()}
                  >
                    <DownloadIcon className="mr-1.5 size-3.5" aria-hidden="true" />
                    {downloadExport.isPending
                      ? t("privacy.export.downloading")
                      : t("privacy.export.button")}
                  </Button>
                </div>
              </div>
            </SectionCard>

            <SectionCard
              title={t("privacy.forget.title")}
              description={t("privacy.forget.description")}
            >
              <div className="flex flex-col gap-3">
                {forget.error && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>{localizeApiError(forget.error)}</AlertDescription>
                  </Alert>
                )}
                {forget.isSuccess && !confirmForget && (
                  <Alert role="status">
                    <AlertDescription>{t("privacy.forget.done")}</AlertDescription>
                  </Alert>
                )}
                <div className="flex flex-wrap items-center gap-2">
                  {confirmForget ? (
                    <>
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        disabled={forget.isPending}
                        onClick={() =>
                          forget.mutate(undefined, { onSuccess: () => setConfirmForget(false) })
                        }
                      >
                        {forget.isPending
                          ? t("privacy.forget.deleting")
                          : t("privacy.forget.confirm")}
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        disabled={forget.isPending}
                        onClick={() => setConfirmForget(false)}
                      >
                        {t("common.cancel")}
                      </Button>
                    </>
                  ) : (
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      onClick={() => {
                        forget.reset();
                        setConfirmForget(true);
                      }}
                    >
                      {t("privacy.forget.button")}
                    </Button>
                  )}
                </div>
              </div>
            </SectionCard>

            <SectionCard title={t("privacy.notificationsTitle")}>
              {(notifications.data?.length ?? 0) > 0 ? (
                <ul className="flex max-h-[40vh] flex-col divide-y divide-border/60 overflow-y-auto overscroll-contain">
                  {notifications.data?.map((item) => (
                    <li key={item.id} className="flex flex-col gap-1 py-3 text-sm first:pt-0">
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
                          {item.channel === "sms" ? (
                            <SmartphoneIcon
                              className="size-3.5 shrink-0 text-muted-foreground"
                              aria-label={t("privacy.channelSms")}
                            />
                          ) : (
                            <MailIcon
                              className="size-3.5 shrink-0 text-muted-foreground"
                              aria-label={t("privacy.channelEmail")}
                            />
                          )}
                          {item.subject}
                        </span>
                        <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                          {formatDateTime(item.created_at)}
                        </span>
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">{item.body}</p>
                    </li>
                  ))}
                </ul>
              ) : (
                <Note>
                  {notifications.isPending
                    ? t("privacy.loadingNotifications")
                    : t("privacy.emptyNotifications")}
                </Note>
              )}
            </SectionCard>
          </aside>
        </div>
      </main>
    </CitizenLayout>
  );
}
