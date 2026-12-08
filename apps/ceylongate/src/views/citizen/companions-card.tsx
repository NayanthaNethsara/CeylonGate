import { useState, type FormEvent } from "react";
import { UserPlusIcon, UsersIcon } from "lucide-react";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { useAddCitizenCompanion, useCitizenProfile } from "@/lib/queries";
import { NIC_PATTERN, companionLabel, normalizeNic } from "@/views/citizen/companion-label";

/**
 * People the citizen books for. Only the NIC is needed; the name is the
 * citizen's own label. The registry is never asked who owns a NIC.
 */
export function CompanionsCard() {
  const { t, localizeApiError } = useI18n();
  const profile = useCitizenProfile();
  const addCompanion = useAddCitizenCompanion();
  const [nic, setNic] = useState("");
  const [label, setLabel] = useState("");
  const [nicError, setNicError] = useState<string | null>(null);
  const companions = profile.data?.companions ?? [];

  function handleAdd(event: FormEvent) {
    event.preventDefault();
    const normalized = normalizeNic(nic);
    if (!NIC_PATTERN.test(normalized)) {
      setNicError(t("book.partyNicInvalid"));
      return;
    }
    setNicError(null);
    addCompanion.mutate(
      { nic_no: normalized, name: label.trim() },
      {
        onSuccess: () => {
          setNic("");
          setLabel("");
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
          <ul className="flex flex-col divide-y divide-border/60">
            {companions.map((companion) => (
              <li
                key={companion.nic_no}
                className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm first:pt-0"
              >
                <span className="inline-flex items-center gap-2 font-medium text-foreground">
                  <UsersIcon className="size-3.5 text-muted-foreground" aria-hidden="true" />
                  {companionLabel(companion)}
                  {companion.name && companion.relation && (
                    <span className="text-xs font-normal text-muted-foreground">
                      ({companion.relation})
                    </span>
                  )}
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

        <form
          onSubmit={handleAdd}
          aria-label={t("privacy.companionsTitle")}
          className="grid gap-3 border-t border-border/60 pt-4 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end"
        >
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="comp-nic">{t("privacy.companionNic")}</Label>
            <Input
              id="comp-nic"
              name="nic_no"
              required
              autoCorrect="off"
              autoCapitalize="characters"
              spellCheck={false}
              aria-invalid={nicError ? true : undefined}
              value={nic}
              onChange={(event) => setNic(event.target.value)}
              placeholder="951234567V"
              className="font-mono"
            />
          </div>
          <div className="flex flex-col gap-1.5">
            <Label htmlFor="comp-label">{t("profile.companionLabel")}</Label>
            <Input
              id="comp-label"
              name="name"
              maxLength={80}
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder={t("profile.companionLabelPlaceholder")}
            />
          </div>
          <Button type="submit" disabled={addCompanion.isPending}>
            <UserPlusIcon aria-hidden="true" />
            {addCompanion.isPending ? t("privacy.companionSaving") : t("privacy.companionSave")}
          </Button>
          {(nicError || addCompanion.error) && (
            <p role="alert" className="text-xs text-destructive sm:col-span-3">
              {nicError ?? localizeApiError(addCompanion.error)}
            </p>
          )}
        </form>
      </div>
    </SectionCard>
  );
}
