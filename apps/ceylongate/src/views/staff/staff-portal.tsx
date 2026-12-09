import type { ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { navFor } from "@/components/gov-nav";
import { LanguageSwitcher } from "@/components/language-switcher";
import { Persona, Portal } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { useI18n } from "@/lib/i18n/context";
import { useMe, usePortalEvents } from "@/lib/queries";
import { StaffInboxButton } from "@/views/staff/staff-inbox-button";

export function StaffPortal({
  actions,
  viewportFit,
  children,
}: {
  actions?: ReactNode;
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const { t } = useI18n();
  const me = useMe().data;
  const staff = me?.staff;
  usePortalEvents(Boolean(staff));

  return (
    <Portal
      viewportFit={viewportFit}
      nav={{
        label: t("staff.nav.toolsGroup"),
        items: navFor(me?.kind === "staff" ? me.tools : [], t),
        note: t("staff.nav.toolsNote"),
      }}
      subtitle={<GovernmentLine prefix={t("staff.nav.officerWorkspace")} />}
      actions={
        <>
          {actions}
          <StaffInboxButton enabled={Boolean(staff)} />
          <LanguageSwitcher />
          <Persona
            role={staff?.role_label}
            name={staff ? `${staff.name} · ${staff.office}` : t("staff.nav.signingIn")}
          />
          <SignOutButton />
        </>
      }
    >
      {children}
    </Portal>
  );
}
