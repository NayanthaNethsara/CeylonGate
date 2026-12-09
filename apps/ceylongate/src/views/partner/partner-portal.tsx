import type { ReactNode } from "react";
import { FileCheck2Icon, KeyRoundIcon, LayoutGridIcon } from "lucide-react";
import { LanguageSwitcher } from "@/components/language-switcher";
import { Portal } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { useI18n } from "@/lib/i18n/context";

export function PartnerPortal({ actions, children }: { actions: ReactNode; children: ReactNode }) {
  const { t } = useI18n();
  const partnerNav = {
    label: t("partner.nav.yourAccount"),
    items: [
      { label: t("partner.nav.overview"), to: "/partner", icon: LayoutGridIcon },
      { label: t("partner.nav.keysAndAgents"), to: "/partner/keys", icon: KeyRoundIcon },
      { label: t("partner.nav.consentPreview"), to: "/consent/demo", icon: FileCheck2Icon },
    ],
  };

  return (
    <Portal
      nav={partnerNav}
      subtitle={<span className="text-xs text-muted-foreground">{t("partner.nav.subtitle")}</span>}
      actions={
        <>
          <LanguageSwitcher />
          {actions}
          <SignOutButton />
        </>
      }
    >
      {children}
    </Portal>
  );
}
