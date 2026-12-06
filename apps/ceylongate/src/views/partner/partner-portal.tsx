import type { ReactNode } from "react";
import { FileCheck2Icon, KeyRoundIcon, LayoutGridIcon } from "lucide-react";
import { SignOutButton } from "@/components/sign-out-button";
import { Portal } from "@/components/portal-layout";

const partnerNav = {
  label: "Your account",
  items: [
    { label: "Overview", to: "/partner", icon: LayoutGridIcon },
    { label: "API keys and agents", to: "/partner/keys", icon: KeyRoundIcon },
    { label: "Consent page preview", to: "/consent/demo", icon: FileCheck2Icon },
  ],
};

export function PartnerPortal({ actions, children }: { actions: ReactNode; children: ReactNode }) {
  return (
    <Portal
      nav={partnerNav}
      subtitle={
        <span className="text-xs text-muted-foreground">
          Partner portal · Government of Sri Lanka
        </span>
      }
      actions={
        <>
          {actions}
          <SignOutButton />
        </>
      }
    >
      {children}
    </Portal>
  );
}
