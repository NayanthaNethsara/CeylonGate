import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { ChoiceToggle } from "@/components/choice-toggle";
import { Persona, Portal, type PortalNav } from "@/components/portal-layout";
import { buttonVariants } from "@/components/ui/button";

type StaffRole = "warden" | "immigration" | "supervisor";

const myWork = { label: "My work", to: "/staff" };

const staff: Record<StaffRole, { role: string; name: string; tools: PortalNav["items"] }> = {
  warden: {
    role: "Wildlife warden",
    name: "K. Perera · Yala",
    tools: [myWork, { label: "Command Box", to: "/staff/command" }],
  },
  immigration: {
    role: "Immigration officer",
    name: "R. Jayasinghe · Battaramulla",
    tools: [myWork, { label: "Workbench", to: "/staff/workbench" }],
  },
  supervisor: {
    role: "Railways supervisor",
    name: "N. Wickramasinghe · Kandy",
    tools: [myWork, { label: "Capacity", to: "/staff/capacity" }],
  },
};

const languages = [
  { value: "si", label: "සිං", lang: "si" },
  { value: "ta", label: "தமி", lang: "ta" },
  { value: "en", label: "EN" },
];

export function StaffPortal({
  role,
  footer,
  children,
}: {
  role: StaffRole;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const [language, setLanguage] = useState("en");
  const member = staff[role];

  return (
    <Portal
      nav={{
        label: "Your tools",
        items: member.tools,
        note: "You see the tools your role allows. Roles are set by your department admin.",
      }}
      footer={footer}
      subtitle={<GovernmentLine prefix="Officer workspace" />}
      actions={
        <>
          <ChoiceToggle
            label="Interface language"
            choices={languages}
            value={language}
            onChange={setLanguage}
          />
          <Persona role={member.role} name={member.name} />
          <Link to="/login" className={buttonVariants({ variant: "ghost", size: "sm" })}>
            Sign out
          </Link>
        </>
      }
    >
      {children}
    </Portal>
  );
}
