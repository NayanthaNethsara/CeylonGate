import { UsersIcon } from "lucide-react";
import { SectionCard } from "@/components/section-card";
import { Note } from "@/components/typography";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";
import { useI18n } from "@/lib/i18n/context";
import { useCitizenProfile } from "@/lib/queries";

function toggleCompanionNic(current: string[], nicNo: string, checked: boolean): string[] {
  if (checked) {
    return current.includes(nicNo) ? current : [...current, nicNo];
  }
  return current.filter((item) => item !== nicNo);
}

export function CompanionPicker({
  selectedNics,
  onChange,
}: {
  selectedNics: string[];
  onChange: (next: string[]) => void;
}) {
  const { t } = useI18n();
  const profile = useCitizenProfile();
  const companions = profile.data?.companions ?? [];

  if (companions.length === 0) return null;

  return (
    <SectionCard title={t("book.partyTitle")}>
      <div className="flex flex-col gap-2">
        <Note className="flex items-center gap-1.5">
          <UsersIcon className="size-3.5" aria-hidden="true" />
          {t("book.partyHint")}
        </Note>
        <div className="flex flex-wrap gap-4 pt-1">
          {companions.map((companion) => {
            const id = `comp-${companion.nic_no}`;
            const checked = selectedNics.includes(companion.nic_no);
            return (
              <div key={companion.nic_no} className="flex items-center gap-2 text-sm">
                <Checkbox
                  id={id}
                  checked={checked}
                  onCheckedChange={(value) =>
                    onChange(toggleCompanionNic(selectedNics, companion.nic_no, value === true))
                  }
                />
                <Label htmlFor={id} className="font-normal">
                  {companion.name} ({companion.relation})
                </Label>
              </div>
            );
          })}
        </div>
      </div>
    </SectionCard>
  );
}
