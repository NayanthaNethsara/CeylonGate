import { useState, type FormEvent } from "react";
import { MailIcon, UserPlusIcon, UsersIcon } from "lucide-react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { formatColomboDateTime, maskNic } from "@/lib/format";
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
          eyebrow="පෞද්ගලිකත්වය · Privacy & Data"
          title="Consents, data access log & notifications"
          description="Control which businesses can act for you and review every recorded access to your government records."
        />

        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_420px]">
          <section className="flex min-w-0 flex-col gap-5">
            <SectionCard title="Family & travel companions">
              <div lang="en" className="flex flex-col gap-4">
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
                          NIC {maskNic(companion.nic_no)}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <Note>
                    {profile.isPending
                      ? "Loading saved companions…"
                      : "No companions saved yet. Add family members for faster train and safari bookings."}
                  </Note>
                )}

                {addCompanion.error && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>{addCompanion.error.message}</AlertDescription>
                  </Alert>
                )}

                <form
                  onSubmit={handleAddCompanion}
                  aria-label="Add family companion"
                  className="grid gap-3 border-t border-border/60 pt-3 sm:grid-cols-3 sm:items-end"
                >
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="comp-name">Full name</Label>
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
                    <Label htmlFor="comp-nic">NIC number</Label>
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
                      <Label htmlFor="comp-relation">Relation</Label>
                      <Input
                        id="comp-relation"
                        name="relation"
                        required
                        value={compRelation}
                        onChange={(event) => setCompRelation(event.target.value)}
                        placeholder="Sister"
                      />
                    </div>
                    <Button type="submit" disabled={addCompanion.isPending} className="self-end">
                      <UserPlusIcon aria-hidden="true" />
                      {addCompanion.isPending ? "Saving…" : "Add"}
                    </Button>
                  </div>
                </form>
              </div>
            </SectionCard>

            <SectionCard title="Partner consents">
              <div id="consents" lang="en" className="flex flex-col gap-3">
                {(withdrawConsent.error ?? withdrawAll.error) && (
                  <Alert variant="destructive" role="alert">
                    <AlertDescription>
                      {(withdrawConsent.error ?? withdrawAll.error)?.message}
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
                            ? "Revoking…"
                            : `Confirm revoke all (${activeConsents.length})`}
                        </Button>
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          disabled={withdrawAll.isPending}
                          onClick={() => setConfirmRevokeAll(false)}
                        >
                          Cancel
                        </Button>
                      </>
                    ) : (
                      <Button
                        type="button"
                        variant="destructive"
                        size="sm"
                        onClick={() => setConfirmRevokeAll(true)}
                      >
                        Revoke all access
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
                          {consent.status.replace(/_/g, " ")}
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
                          Withdraw consent
                        </Button>
                      )}
                    </div>
                  ))
                ) : (
                  <Note>
                    {consents.isPending
                      ? "Loading partner consents…"
                      : "You have not granted consent to any business."}
                  </Note>
                )}
              </div>
            </SectionCard>

            <SectionCard title="Service notifications">
              <div lang="en" className="flex flex-col gap-3">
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
                          {formatColomboDateTime(item.created_at)}
                        </span>
                      </div>
                      <p className="text-xs leading-relaxed text-muted-foreground">{item.body}</p>
                    </div>
                  ))
                ) : (
                  <Note>
                    {notifications.isPending
                      ? "Loading email notifications…"
                      : "No notifications yet."}
                  </Note>
                )}
              </div>
            </SectionCard>
          </section>

          <aside className="flex min-w-0 flex-col gap-4">
            <SectionCard title="ඔබේ දත්ත · Who used your data">
              <div lang="en">
                {(dataLog.data?.length ?? 0) > 0 ? (
                  <KeyValueList
                    items={
                      dataLog.data?.map((entry) => ({
                        label: `${entry.what} (${entry.outcome})`,
                        value: formatColomboDateTime(entry.ts),
                      })) ?? []
                    }
                  />
                ) : (
                  <Note>
                    {dataLog.isPending ? "Loading data access log…" : "No recorded actions yet."}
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
