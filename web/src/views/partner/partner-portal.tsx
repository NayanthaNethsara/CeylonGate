import type { ReactNode } from "react";
import { Link } from "react-router";
import { Portal } from "@/components/portal-layout";

const partnerNav = {
  label: "Your account",
  items: [
    { label: "Overview", to: "/partner" },
    { label: "API keys and agents", to: "/partner/keys" },
    { label: "Consent page preview", to: "/consent/demo" },
  ],
};

export function PartnerPortal({
  actions,
  footer = "Prototype. Ministry systems are sandboxed. Demo data.",
  children,
}: {
  actions: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Portal
      nav={partnerNav}
      subtitle={
        <span className="text-xs text-muted-foreground">
          Partner portal · Government of Sri Lanka
        </span>
      }
      footer={footer}
      actions={
        <>
          {actions}
          <Link to="/login" className="text-sm">
            Sign out
          </Link>
        </>
      }
    >
      {children}
    </Portal>
  );
}
