import type { ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { SignOutButton } from "@/components/sign-out-button";
import { Persona, Portal } from "@/components/portal-layout";
import { Badge } from "@/components/ui/badge";

const adminNav = {
  label: "Administration",
  items: [
    { label: "Partners", to: "/admin/partners" },
    { label: "Staff and roles", to: "/admin/staff" },
    { label: "Services and policies", to: "/admin/policies" },
    { label: "Oversight", to: "/admin/oversight" },
  ],
};

const members = {
  admin: { role: "Platform admin", name: "A. Rajapaksha · Platform office" },
  auditor: { role: "Oversight", name: "D. Silva · Auditor" },
};

export function AdminPortal({
  member = "admin",
  children,
}: {
  member?: keyof typeof members;
  children: ReactNode;
}) {
  const { role, name } = members[member];
  return (
    <Portal
      nav={adminNav}
      subtitle={<GovernmentLine prefix="Administration" />}
      footer="Prototype. Ministry systems are sandboxed. Demo data."
      actions={
        <>
          {member === "auditor" && (
            <Badge variant="outline" className="gap-1.5 text-primary">
              <span aria-hidden="true" className="size-1.5 animate-pulse bg-primary" />
              Live
            </Badge>
          )}
          <Persona role={role} name={name} />
          <SignOutButton />
        </>
      }
    >
      {children}
    </Portal>
  );
}
