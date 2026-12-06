import { ChoiceToggle } from "@/components/choice-toggle";
import { isLocale, useI18n } from "@/lib/i18n/context";
import { LOCALE_META, SUPPORTED_LOCALES, type Locale } from "@/lib/i18n/types";

export function LanguageSwitcher({ onSelectLocale }: { onSelectLocale?: (next: Locale) => void }) {
  const { locale, setLocale, t } = useI18n();

  const choices = SUPPORTED_LOCALES.map((code) => ({
    value: code,
    label: LOCALE_META[code].label,
    lang: code,
  }));

  return (
    <ChoiceToggle
      label={t("common.language")}
      choices={choices}
      value={locale}
      onChange={(next) => {
        if (!isLocale(next)) return;
        setLocale(next);
        onSelectLocale?.(next);
      }}
    />
  );
}
