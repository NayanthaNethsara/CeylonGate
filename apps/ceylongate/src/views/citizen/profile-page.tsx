import { useState } from "react";
import { Link } from "react-router";
import { EyeIcon, EyeOffIcon } from "lucide-react";
import { KeyValueList, SectionCard } from "@/components/section-card";
import { Note, PageHeader } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { maskNic } from "@/lib/format";
import { isLocale, useI18n } from "@/lib/i18n/context";
import { LOCALE_META } from "@/lib/i18n/types";
import { useCitizenProfile } from "@/lib/queries";
import { CitizenLayout } from "@/views/citizen/citizen-layout";
import { CompanionsCard } from "@/views/citizen/companions-card";

/** Citizen identity details and the people they book for. */
export function ProfilePage() {
  const { t } = useI18n();
  const profile = useCitizenProfile();
  const [showNic, setShowNic] = useState(false);
  const data = profile.data;
  const language =
    data?.preferred_language && isLocale(data.preferred_language)
      ? LOCALE_META[data.preferred_language].label
      : "—";

  return (
    <CitizenLayout>
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-xl flex-1 flex-col gap-6 px-4 py-6 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow={t("profile.eyebrow")}
          title={t("profile.title")}
          description={t("profile.description")}
        />

        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
          <SectionCard title={t("profile.detailsTitle")}>
            <div className="flex flex-col gap-4">
              <KeyValueList
                items={[
                  { label: t("profile.fullName"), value: data?.name ?? "—" },
                  {
                    label: t("profile.nic"),
                    mono: true,
                    value: data?.nic ? (
                      <span className="inline-flex items-center gap-2">
                        {showNic ? data.nic : maskNic(data.nic)}
                        <Button
                          type="button"
                          variant="ghost"
                          size="icon-xs"
                          aria-label={showNic ? t("profile.hideNic") : t("profile.showNic")}
                          aria-pressed={showNic}
                          onClick={() => setShowNic((value) => !value)}
                        >
                          {showNic ? (
                            <EyeOffIcon aria-hidden="true" />
                          ) : (
                            <EyeIcon aria-hidden="true" />
                          )}
                        </Button>
                      </span>
                    ) : (
                      "—"
                    ),
                  },
                  {
                    label: t("profile.language"),
                    value: (
                      <span className="inline-flex items-center gap-2">
                        {language}
                        <Link
                          to="/citizen/settings"
                          className="text-xs font-normal text-primary underline-offset-4 hover:underline"
                        >
                          {t("profile.changeInSettings")}
                        </Link>
                      </span>
                    ),
                  },
                ]}
              />
              <Note>{t("profile.detailsNote")}</Note>
            </div>
          </SectionCard>

          <CompanionsCard />
        </div>
      </main>
    </CitizenLayout>
  );
}
