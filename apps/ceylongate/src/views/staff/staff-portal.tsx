import { useState, type ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { ChoiceToggle } from "@/components/choice-toggle";
import { navFor } from "@/components/gov-nav";
import { Persona, Portal } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { useMe, usePortalEvents } from "@/lib/queries";

const languages = [
  { value: "si", label: "සිං", lang: "si" },
  { value: "ta", label: "தமி", lang: "ta" },
  { value: "en", label: "EN" },
];

export function StaffPortal({
  footer,
  actions,
  children,
}: {
  footer?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  const [language, setLanguage] = useState("en");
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
      footer={footer}
      subtitle={<GovernmentLine prefix="Officer workspace" />}
      actions={
        <>
          {actions}
          <ChoiceToggle
            label="Interface language"
            choices={languages}
            value={language}
            onChange={setLanguage}
          />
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
