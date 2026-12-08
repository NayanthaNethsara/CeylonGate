import { useState } from "react";
import { MailIcon } from "lucide-react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import {
  useCitizenConsents,
  useCitizenNotifications,
  useDataLog,
  useWithdrawAllConsents,
  useWithdrawConsent,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

export function PrivacyPage() {
  const { t, formatDateTime, formatStatus, formatAction, localizeApiError } = useI18n();
  const dataLog = useDataLog();
  const consents = useCitizenConsents();
  const notifications = useCitizenNotifications();
  const withdrawConsent = useWithdrawConsent();
  const withdrawAll = useWithdrawAllConsents();
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);
  const activeConsents = (consents.data ?? []).filter((consent) => consent.status === "in_use");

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

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_420px]">
          <section className="flex min-w-0 flex-col gap-5">
            <SectionCard title={t("privacy.consentsTitle")}>
              <div id="consents" className="flex flex-col gap-3">
                {(withdrawConsent.error ?? withdrawAll.error) && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>
                      {localizeApiError(withdrawConsent.error ?? withdrawAll.error)}
                    </AlertDescription>
                  </Alert>
                )}
                {activeConsents.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 border-b border-border/60 pb-3">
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
                          variant="outline"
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
                {(consents.data?.length ?? 0) > 0 ? (
                  consents.data?.map((consent) => (
                    <div
                      key={consent.id}
                      className="flex flex-col gap-1.5 border-b border-border/60 pb-3 last:border-b-0 last:pb-0"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-foreground">
                          {consent.partner_name}
                        </span>
                        <Badge variant={consent.status === "in_use" ? "secondary" : "outline"}>
                          {formatStatus(consent.status)}
                        </Badge>
                      </div>
                      <span className="text-xs text-muted-foreground">
                        {consent.items.join(" · ")}
                      </span>
                      {consent.status === "in_use" && (
                        <Button
                          type="button"
                          variant="destructive"
                          size="sm"
                          className="mt-1 self-start"
                          disabled={withdrawConsent.isPending}
                          onClick={() => withdrawConsent.mutate({ id: consent.id })}
                        >
                          {t("privacy.withdraw")}
                        </Button>
                      )}
                    </div>
                  ))
                ) : (
                  <Note>
                    {consents.isPending ? t("privacy.loadingConsents") : t("privacy.emptyConsents")}
                  </Note>
                )}
              </div>
            </SectionCard>

            <SectionCard title={t("privacy.notificationsTitle")}>
              <div className="flex flex-col gap-3">
                {(notifications.data?.length ?? 0) > 0 ? (
                  notifications.data?.map((item) => (
                    <div
                      key={item.id}
                      className="flex flex-col gap-1 border-b border-border/60 pb-3 text-sm last:border-b-0 last:pb-0"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1.5 font-medium text-foreground">
                          <MailIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                          {item.subject}
                        </span>
                        <span className="font-mono text-xs text-muted-foreground">
                          {formatDateTime(item.created_at)}
                        </span>
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">{item.body}</p>
                    </div>
                  ))
                ) : (
                  <Note>
                    {notifications.isPending
                      ? t("privacy.loadingNotifications")
                      : t("privacy.emptyNotifications")}
                  </Note>
                )}
              </div>
            </SectionCard>
          </section>

          <aside className="flex min-w-0 flex-col gap-4">
            <SectionCard title={t("privacy.dataLogTitle")}>
              <div>
                {(dataLog.data?.length ?? 0) > 0 ? (
                  <KeyValueList
                    items={
                      dataLog.data?.map((entry) => ({
                        label: `${formatAction(entry.action, entry.what)} (${formatStatus(entry.outcome)})`,
                        value: formatDateTime(entry.ts),
                      })) ?? []
                    }
                  />
                ) : (
                  <Note>
                    {dataLog.isPending ? t("privacy.loadingDataLog") : t("privacy.emptyDataLog")}
                  </Note>
                )}
              </div>
            </SectionCard>
          </aside>
        </div>
      </main>
    </CitizenLayout>
  );
}
