import { useState, type FormEvent } from "react";
import { UserPlusIcon, UsersIcon } from "lucide-react";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { useAddCitizenCompanion, useCitizenProfile } from "@/lib/queries";

/** People the citizen books for (family members, travel companions). */
export function CompanionsCard() {
  const { t, localizeApiError } = useI18n();
  const profile = useCitizenProfile();
  const addCompanion = useAddCitizenCompanion();
  const [compName, setCompName] = useState("");
  const [compNic, setCompNic] = useState("");
  const [compRelation, setCompRelation] = useState("");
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
    <SectionCard
      title={t("privacy.companionsTitle")}
      description={t("profile.companionsDescription")}
    >
      <div className="flex flex-col gap-4">
        {companions.length > 0 ? (
          <ul className="flex flex-col gap-2">
            {companions.map((companion) => (
              <li
                key={companion.nic_no}
                className="flex flex-wrap items-center justify-between gap-2 border-b border-border/60 pb-2 text-sm last:border-b-0 last:pb-0"
              >
                <span className="inline-flex items-center gap-2 font-medium text-foreground">
                  <UsersIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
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
            {profile.isPending ? t("privacy.loadingCompanions") : t("privacy.emptyCompanions")}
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
              {addCompanion.isPending ? t("privacy.companionSaving") : t("privacy.companionSave")}
            </Button>
          </div>
        </form>
      </div>
    </SectionCard>
  );
}
