import type { ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { navFor } from "@/components/gov-nav";
import { Persona, Portal } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { useMe, usePortalEvents } from "@/lib/queries";

export function StaffPortal({ actions, children }: { actions?: ReactNode; children: ReactNode }) {
  const me = useMe().data;
  const staff = me?.staff;
  usePortalEvents(Boolean(staff));

  return (
    <Portal
      nav={{
        label: "Your tools",
        items: navFor(me?.kind === "staff" ? me.tools : []),
        note: "You see the tools your role allows. Roles are set by your department admin.",
      }}
      subtitle={<GovernmentLine prefix="Officer workspace" />}
      actions={
        <>
          {actions}
          <Persona
            role={staff?.role_label}
            name={staff ? `${staff.name} · ${staff.office}` : "Signing in…"}
          />
          <SignOutButton />
        </>
      }
    >
      {children}
    </Portal>
  );
}
