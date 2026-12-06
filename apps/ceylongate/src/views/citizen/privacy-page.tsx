import { useState, type FormEvent } from "react";
import { MailIcon, UserPlusIcon, UsersIcon } from "lucide-react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import {
  useAddCitizenCompanion,
  useCitizenConsents,
  useCitizenNotifications,
  useCitizenProfile,
  useDataLog,
  useWithdrawAllConsents,
  useWithdrawConsent,
} from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

export function PrivacyPage() {
  const { t, formatDateTime, formatStatus, formatAction, localizeApiError } = useI18n();
  const profile = useCitizenProfile();
  const addCompanion = useAddCitizenCompanion();
  const dataLog = useDataLog();
  const consents = useCitizenConsents();
  const notifications = useCitizenNotifications();
  const withdrawConsent = useWithdrawConsent();
  const withdrawAll = useWithdrawAllConsents();
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);
  const [compName, setCompName] = useState("");
  const [compNic, setCompNic] = useState("");
  const [compRelation, setCompRelation] = useState("");

  const activeConsents = (consents.data ?? []).filter((consent) => consent.status === "in_use");
  const companions = profile.data?.companions ?? [];

  function handleAddCompanion(event: FormEvent) {
    event.preventDefault();
    if (!compName.trim() || !compNic.trim() || !compRelation.trim()) return;
    addCompanion.mutate(
      {
        name: compName.trim(),
        nic_no: compNic.trim().toUpperCase(),
        relation: compRelation.trim(),
      },
      {
        onSuccess: () => {
          setCompName("");
          setCompNic("");
          setCompRelation("");
        },
      },
    );
  }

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
            <SectionCard title={t("privacy.companionsTitle")}>
              <div className="flex flex-col gap-4">
                {companions.length > 0 ? (
                  <ul className="flex flex-col gap-2">
                    {companions.map((companion) => (
                      <li
                        key={companion.nic_no}
                        className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-2 text-sm last:border-b-0 last:pb-0"
                      >
                        <span className="inline-flex items-center gap-2 font-medium text-foreground">
                          <UsersIcon
                            className="size-3.5 text-muted-foreground"
                            aria-hidden="true"
                          />
                          {companion.name}
                          <span className="text-xs font-normal text-muted-foreground">
                            ({companion.relation})
                          </span>
                        </span>
                        <span className="font-mono text-xs text-muted-foreground">
                          {t("common.nicLabel")} {maskNic(companion.nic_no)}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <Note>
                    {profile.isPending
                      ? t("privacy.loadingCompanions")
                      : t("privacy.emptyCompanions")}
                  </Note>
                )}

                {addCompanion.error && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>{localizeApiError(addCompanion.error)}</AlertDescription>
                  </Alert>
                )}

                <form
                  onSubmit={handleAddCompanion}
                  aria-label={t("privacy.companionsTitle")}
                  className="grid gap-3 border-t border-border/60 pt-3 sm:grid-cols-3 sm:items-end"
                >
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="comp-name">{t("privacy.companionFullName")}</Label>
                    <Input
                      id="comp-name"
                      name="name"
                      required
                      value={compName}
                      onChange={(event) => setCompName(event.target.value)}
                      placeholder="Nadee Perera"
                    />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="comp-nic">{t("privacy.companionNic")}</Label>
                    <Input
                      id="comp-nic"
                      name="nic_no"
                      required
                      autoCorrect="off"
                      autoCapitalize="characters"
                      spellCheck={false}
                      value={compNic}
                      onChange={(event) => setCompNic(event.target.value)}
                      placeholder="951234567V"
                    />
                  </div>
                  <div className="flex gap-2">
                    <div className="flex flex-1 flex-col gap-1.5">
                      <Label htmlFor="comp-relation">{t("privacy.companionRelation")}</Label>
                      <Input
                        id="comp-relation"
                        name="relation"
                        required
                        value={compRelation}
                        onChange={(event) => setCompRelation(event.target.value)}
                        placeholder={t("privacy.companionRelationPlaceholder")}
                      />
                    </div>
                    <Button type="submit" disabled={addCompanion.isPending} className="self-end">
                      <UserPlusIcon aria-hidden="true" />
                      {addCompanion.isPending
                        ? t("privacy.companionSaving")
                        : t("privacy.companionSave")}
                    </Button>
                  </div>
                </form>
              </div>
            </SectionCard>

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
