import { useEffect, useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { LanguageSwitcher } from "@/components/language-switcher";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { Toggle } from "@/components/ui/toggle";
import { maskNic } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useCitizenProfile, useMe, useUpdateCitizenPreferences } from "@/lib/queries";
import { cn } from "@/lib/utils";
import {
  CitizenAlertsBanner,
  CitizenNotificationsButton,
} from "@/views/citizen/citizen-alerts-banner";

const primaryPages: { labelKey: TranslationKey; to: string; end: boolean }[] = [
  { labelKey: "nav.services", to: "/citizen/services", end: false },
  { labelKey: "nav.bookings", to: "/citizen/bookings", end: true },
  { labelKey: "nav.privacy", to: "/citizen/privacy", end: true },
  { labelKey: "nav.assistant", to: "/citizen/assistant", end: true },
];

export function CitizenLayout({
  footer,
  viewportFit = false,
  children,
}: {
  footer?: ReactNode;
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const { locale, syncFromProfile, t } = useI18n();
  const [largeText, setLargeText] = useState(false);
  const me = useMe().data;
  const profile = useCitizenProfile();
  const updatePreferences = useUpdateCitizenPreferences();

  useEffect(() => {
    if (profile.data?.preferred_language) {
      syncFromProfile(profile.data.preferred_language);
    }
  }, [profile.data?.preferred_language, syncFromProfile]);

  const lockViewport = viewportFit && !largeText;
  const resolvedFooter = footer ?? t("common.sandboxNotice");

  const header = (
    <GovHeader>
      <nav
        aria-label={t("nav.primaryLabel")}
        className="order-last w-full border-t border-border/50 pt-2 lg:order-none lg:mr-auto lg:ml-4 lg:w-auto lg:border-t-0 lg:pt-0"
      >
        <ul className="flex flex-wrap items-center gap-x-6 gap-y-1">
          {primaryPages.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex items-center border-b-2 py-1 text-sm font-medium whitespace-nowrap transition-colors",
                    isActive
                      ? "border-primary text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {t(item.labelKey)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <LanguageSwitcher
        onSelectLocale={(next) => updatePreferences.mutate({ preferred_language: next })}
      />
      <CitizenNotificationsButton />
      <Toggle
        variant="outline"
        size="sm"
        aria-label={t("common.largerText")}
        pressed={largeText}
        onPressedChange={setLargeText}
      >
        A+
      </Toggle>
      {me?.name && (
        <span className="hidden border border-border/60 bg-muted/60 px-3 py-1 text-xs font-medium text-foreground sm:inline">
          {me.name} ·{" "}
          <span className="font-mono text-muted-foreground">
            {t("common.nicLabel")} {maskNic(me.nic)}
          </span>
        </span>
      )}
      <SignOutButton />
    </GovHeader>
  );

  const body = (
    <div lang={locale} className={cn("flex min-h-0 flex-1 flex-col", largeText && "[zoom:1.2]")}>
      <CitizenAlertsBanner />
      {children}
    </div>
  );

  return (
    <PortalShell viewportFit={lockViewport} footer={resolvedFooter} header={header}>
      {body}
    </PortalShell>
  );
}
