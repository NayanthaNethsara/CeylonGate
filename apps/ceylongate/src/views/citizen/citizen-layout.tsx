import { useEffect, type ReactNode } from "react";
import { NavLink } from "react-router";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useLargeText } from "@/lib/large-text";
import { useCitizenProfile, useMe } from "@/lib/queries";
import { cn } from "@/lib/utils";
import { CitizenAccountMenu } from "@/views/citizen/citizen-account-menu";
import { ServicesMenu } from "@/views/citizen/services-menu";
import {
  CitizenAlertsBanner,
  CitizenNotificationsButton,
} from "@/views/citizen/citizen-alerts-banner";

const primaryPages: { labelKey: TranslationKey; to: string; end: boolean }[] = [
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
  const largeText = useLargeText();
  const me = useMe().data;
  const profile = useCitizenProfile();

  useEffect(() => {
    if (profile.data?.preferred_language) {
      syncFromProfile(profile.data.preferred_language);
    }
  }, [profile.data?.preferred_language, syncFromProfile]);

  const lockViewport = viewportFit && !largeText;
  const resolvedFooter = footer ?? t("common.sandboxNotice");

  const header = (
    <GovHeader
      nav={
        <nav
          aria-label={t("nav.primaryLabel")}
          className="order-last -mx-4 w-[calc(100%+2rem)] [scrollbar-width:none] overflow-x-auto border-t border-border/50 px-4 pt-2 sm:-mx-6 sm:w-[calc(100%+3rem)] sm:px-6 lg:order-none lg:mx-0 lg:ml-4 lg:w-auto lg:overflow-visible lg:border-t-0 lg:px-0 lg:pt-0"
        >
          <ul className="flex items-center gap-x-6 gap-y-1 lg:flex-wrap">
            <li>
              <ServicesMenu />
            </li>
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
      }
    >
      <CitizenNotificationsButton />
      <CitizenAccountMenu
        name={me?.name ?? profile.data?.name}
        nic={me?.nic ?? profile.data?.nic ?? undefined}
      />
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
