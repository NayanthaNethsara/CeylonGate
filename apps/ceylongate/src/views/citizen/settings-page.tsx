import type { ReactNode } from "react";
import { ChoiceToggle } from "@/components/choice-toggle";
import { LanguageSwitcher } from "@/components/language-switcher";
import { PageHeader } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent } from "@/components/ui/card";
import { useI18n } from "@/lib/i18n/context";
import { setLargeText, useLargeText } from "@/lib/large-text";
import { useUpdateCitizenPreferences } from "@/lib/queries";
import { setStoredTheme, useTheme, type Theme } from "@/lib/theme";
import { CitizenLayout } from "@/views/citizen/citizen-layout";

function SettingRow({
  id,
  title,
  description,
  children,
}: {
  id: string;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className="flex flex-col gap-3 py-5 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between sm:gap-8"
    >
      <div className="flex max-w-[52ch] flex-col gap-1">
        <h2 id={id} className="text-sm font-semibold">
          {title}
        </h2>
        <p className="text-[13px] leading-relaxed text-muted-foreground">{description}</p>
      </div>
      <div className="shrink-0">{children}</div>
    </section>
  );
}

/** Citizen preferences: language (saved to the account), theme and text size (this device). */
export function SettingsPage() {
  const { t, localizeApiError } = useI18n();
  const updatePreferences = useUpdateCitizenPreferences();
  const theme = useTheme();
  const largeText = useLargeText();

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-3xl flex-1 flex-col gap-6 px-4 py-6 sm:px-6"
      >
        <PageHeader
          eyebrow={t("profile.eyebrow")}
          title={t("settings.title")}
          description={t("settings.description")}
        />

        {updatePreferences.error && (
          <Alert variant="destructive" role="alert">
            <AlertDescription>{localizeApiError(updatePreferences.error)}</AlertDescription>
          </Alert>
        )}

        <Card>
          <CardContent className="flex flex-col divide-y divide-border/60">
            <SettingRow
              id="setting-language"
              title={t("settings.languageTitle")}
              description={t("settings.languageBody")}
            >
              <LanguageSwitcher
                onSelectLocale={(next) => updatePreferences.mutate({ preferred_language: next })}
              />
            </SettingRow>
            <SettingRow
              id="setting-appearance"
              title={t("settings.appearanceTitle")}
              description={t("settings.appearanceBody")}
            >
              <ChoiceToggle<Theme>
                label={t("settings.appearanceTitle")}
                value={theme}
                onChange={setStoredTheme}
                choices={[
                  { value: "light", label: t("common.light") },
                  { value: "dark", label: t("common.dark") },
                ]}
              />
            </SettingRow>
            <SettingRow
              id="setting-text-size"
              title={t("settings.textSizeTitle")}
              description={t("settings.textSizeBody")}
            >
              <ChoiceToggle<"standard" | "large">
                label={t("settings.textSizeTitle")}
                value={largeText ? "large" : "standard"}
                onChange={(value) => setLargeText(value === "large")}
                choices={[
                  { value: "standard", label: t("settings.textStandard") },
                  { value: "large", label: t("settings.textLarge") },
                ]}
              />
            </SettingRow>
          </CardContent>
        </Card>
      </main>
    </CitizenLayout>
  );
}
