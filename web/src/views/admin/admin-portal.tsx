import type { ReactNode } from "react";
import { Link } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { Persona, Portal } from "@/components/portal-layout";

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
            <span className="flex items-center gap-2 text-sm font-semibold text-primary">
              <span aria-hidden="true" className="size-2 animate-pulse bg-primary" />
              Live
            </span>
          )}
          <Persona role={role} name={name} />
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
