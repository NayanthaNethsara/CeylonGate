import { useState, type ReactNode } from "react";
import { Link } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { Persona, Portal, type PortalNav } from "@/components/portal-layout";
import { Segmented } from "@/components/segmented";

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
  sidebar,
  footer,
  children,
}: {
  role: StaffRole;
  sidebar?: ReactNode;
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
      sidebar={sidebar}
      footer={footer}
      subtitle={<GovernmentLine prefix="Officer workspace" />}
      actions={
        <>
          <Segmented
            label="Interface language"
            size="sm"
            options={languages}
            value={language}
            onChange={setLanguage}
          />
          <Persona role={member.role} name={member.name} />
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
