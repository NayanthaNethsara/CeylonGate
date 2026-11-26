import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { buttonVariants } from "@/components/ui/button";
import { Toggle } from "@/components/ui/toggle";
import { cn } from "@/lib/utils";

const citizenNav = [
  { label: "සහායක", to: "/citizen" },
  { label: "මගේ වෙන්කිරීම්", to: "/citizen/bookings" },
];

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "EN", lang: "en" },
];

export function CitizenLayout({ footer, children }: { footer?: ReactNode; children: ReactNode }) {
  const [language, setLanguage] = useState("si");
  const [largeText, setLargeText] = useState(false);

  return (
    <PortalShell
      footer={footer}
      header={
        <GovHeader
          subtitle={
            <span lang="si" className="text-xs text-muted-foreground">
              පුරවැසි සේවා සහායක
            </span>
          }
        >
          <nav
            aria-label="Citizen"
            lang="si"
            className="order-last flex w-full gap-1 overflow-x-auto lg:order-none lg:mr-auto lg:w-auto"
          >
            {citizenNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end
                className={({ isActive }) =>
                  cn(buttonVariants({ variant: isActive ? "secondary" : "ghost" }), "shrink-0")
                }
              >
                {item.label}
              </NavLink>
            ))}
            <a href="#help" className={cn(buttonVariants({ variant: "ghost" }), "shrink-0")}>
              උදව්
            </a>
          </nav>
          <ChoiceToggle
            label="Language"
            choices={languages}
            value={language}
            onChange={setLanguage}
          />
          <Toggle
            variant="outline"
            size="sm"
            aria-label="Larger text"
            pressed={largeText}
            onPressedChange={setLargeText}
          >
            A+
          </Toggle>
          <span className="hidden text-xs text-foreground sm:inline">
            Nimal Perera · NIC ••••342V
          </span>
        </GovHeader>
      }
    >
      <div lang="si" className={cn("flex flex-1 flex-col", largeText && "[zoom:1.2]")}>
        {children}
      </div>
    </PortalShell>
  );
}
