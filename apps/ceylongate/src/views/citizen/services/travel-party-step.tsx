import { useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import { useAddCitizenCompanion, useCitizenProfile } from "@/lib/queries";
import { NIC_PATTERN, companionLabel, normalizeNic } from "@/views/citizen/companion-label";

/**
 * Shown inside a result card after the citizen presses "Book" for more than one
 * person. The citizen is always on the booking; they can name the other seats
 * from saved companions or add someone by NIC. Seats left unnamed are booked as
 * guests, so naming people is optional.
 */
export function TravelPartyStep({
  seats,
  busy,
  confirmLabel,
  onConfirm,
  onCancel,
}: {
  seats: number;
  busy: boolean;
  confirmLabel: string;
  onConfirm: (companionNics: string[]) => void;
  onCancel: () => void;
}) {
  const { t, localizeApiError } = useI18n();
  const profile = useCitizenProfile();
  const addCompanion = useAddCitizenCompanion();
  const companions = profile.data?.companions ?? [];
  const [selected, setSelected] = useState<string[]>([]);
  const [nicDraft, setNicDraft] = useState("");
  const [nicError, setNicError] = useState<string | null>(null);
  const others = seats - 1;
  const full = selected.length >= others;

  function toggle(nic: string, checked: boolean) {
    setSelected((current) =>
      checked ? [...current, nic].slice(0, others) : current.filter((item) => item !== nic),
    );
  }

  function addByNic(event: FormEvent) {
    event.preventDefault();
    const nic = normalizeNic(nicDraft);
    if (!NIC_PATTERN.test(nic)) {
      setNicError(t("book.partyNicInvalid"));
      return;
    }
    setNicError(null);
    addCompanion.mutate(
      { nic_no: nic },
      {
        onSuccess: () => {
          setNicDraft("");
          setSelected((current) =>
            current.includes(nic) ? current : [...current, nic].slice(0, others),
          );
        },
      },
    );
  }

  return (
    <div className="flex flex-col gap-4 border-t border-border/60 bg-muted/30 px-4 py-4 sm:px-6">
      <div className="flex flex-col gap-1">
        <h3 className="text-sm font-semibold">{t("book.partyTitle")}</h3>
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t("book.partyHint", { count: others })}
        </p>
      </div>

      <ul className="flex flex-col gap-2.5">
        <li className="flex items-center gap-2.5 text-sm">
          <Checkbox checked disabled aria-label={t("book.partyYou")} />
          <span className="font-medium">{t("book.partyYou")}</span>
        </li>
        {companions.map((companion) => {
          const id = `party-${companion.nic_no}`;
          const checked = selected.includes(companion.nic_no);
          return (
            <li key={companion.nic_no} className="flex items-center gap-2.5 text-sm">
              <Checkbox
                id={id}
                checked={checked}
                disabled={!checked && full}
                onCheckedChange={(value) => toggle(companion.nic_no, value === true)}
              />
              <Label htmlFor={id} className="font-normal">
                {companionLabel(companion)}
                <span className="ml-2 font-mono text-xs text-muted-foreground">
                  {maskNic(companion.nic_no)}
                </span>
              </Label>
            </li>
          );
        })}
      </ul>

      {!full && (
        <form onSubmit={addByNic} className="flex flex-col gap-1.5">
          <Label htmlFor="party-add-nic" className="text-xs">
            {t("book.partyAddLabel")}
          </Label>
          <div className="flex max-w-sm gap-2">
            <Input
              id="party-add-nic"
              inputMode="text"
              autoCorrect="off"
              autoCapitalize="characters"
              spellCheck={false}
              value={nicDraft}
              aria-invalid={nicError ? true : undefined}
              onChange={(event) => setNicDraft(event.target.value)}
              placeholder="200145600123"
              className="font-mono"
            />
            <Button
              type="submit"
              variant="outline"
              disabled={addCompanion.isPending || !nicDraft.trim()}
            >
              {addCompanion.isPending ? t("privacy.companionSaving") : t("privacy.companionSave")}
            </Button>
          </div>
          {(nicError || addCompanion.error) && (
            <p role="alert" className="text-xs text-destructive">
              {nicError ?? localizeApiError(addCompanion.error)}
            </p>
          )}
        </form>
      )}

      <p className="text-xs text-muted-foreground">
        {t("book.partySummary", { named: selected.length + 1, seats })}
      </p>

      <div className="flex flex-wrap gap-2">
        <Button type="button" disabled={busy} onClick={() => onConfirm(selected)}>
          {confirmLabel}
        </Button>
        <Button type="button" variant="ghost" disabled={busy} onClick={onCancel}>
          {t("book.partyBack")}
        </Button>
      </div>
    </div>
  );
}
