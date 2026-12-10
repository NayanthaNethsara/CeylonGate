import { Note } from "@/components/typography";
import { useI18n } from "@/lib/i18n/context";
import { useChangeEffect } from "@/lib/queries";

/** Who a closure, cancellation or delay would reach, shown before the officer confirms it.
 * The gateway tells each holder when the change is made, so the officer knows what they set
 * off. */
export function ChangeEffectNote({
  target,
  from,
  to,
}: {
  target: string | null;
  from: string;
  to: string;
}) {
  const { t } = useI18n();
  const effect = useChangeEffect(target, from, to);
  if (!target || !from) return null;
  if (effect.isPending) return <Note>{t("staff.effect.loading")}</Note>;
  if (effect.isError || !effect.data) return null;
  const { total, partner, citizen } = effect.data;
  return (
    <Note role="status">
      {total === 0 ? t("staff.effect.none") : t("staff.effect.some", { total, partner, citizen })}
    </Note>
  );
}
