import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { Toggle } from "@/components/ui/toggle";
import { maskNic } from "@/lib/format";
import { useMe } from "@/lib/queries";
import { cn } from "@/lib/utils";

export type CitizenLanguage = "si" | "ta" | "en";

const citizenNav = [
  { label: "සහායක · Assistant", to: "/citizen" },
  { label: "මගේ වෙන්කිරීම් · Bookings", to: "/citizen/bookings" },
];

const languages: { value: CitizenLanguage; label: string; lang: string }[] = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "EN", lang: "en" },
];

export function CitizenLayout({
  language,
  onLanguageChange,
  footer,
  viewportFit = false,
  children,
}: {
  language?: CitizenLanguage;
  onLanguageChange?: (language: CitizenLanguage) => void;
  footer?: ReactNode;
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const [internalLanguage, setInternalLanguage] = useState<CitizenLanguage>("en");
  const [largeText, setLargeText] = useState(false);
  const me = useMe().data;

  const activeLanguage = language ?? internalLanguage;
  const setLanguage = (next: string) => {
    const chosen = next as CitizenLanguage;
    setInternalLanguage(chosen);
    onLanguageChange?.(chosen);
  };

  return (
    <PortalShell
      viewportFit={viewportFit && !largeText}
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
            lang={activeLanguage}
            className="order-last flex w-full gap-1 overflow-x-auto bg-muted p-1 lg:order-none lg:mr-auto lg:w-auto"
          >
            {citizenNav.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end
                className={({ isActive }) =>
                  cn(
                    "inline-flex h-7 shrink-0 items-center justify-center px-3 text-xs font-medium whitespace-nowrap transition-all",
                    isActive
                      ? "bg-background text-foreground shadow-xs"
                      : "text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <ChoiceToggle
            label="Language"
            choices={languages}
            value={activeLanguage}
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
          {me?.name && (
            <span className="hidden border border-border/60 bg-muted/60 px-3 py-1 text-xs font-medium text-foreground sm:inline">
              {me.name} ·{" "}
              <span className="font-mono text-muted-foreground">NIC {maskNic(me.nic)}</span>
            </span>
          )}
          <SignOutButton />
        </GovHeader>
      }
    >
      <div
        lang={activeLanguage}
        className={cn("flex min-h-0 flex-1 flex-col", largeText && "[zoom:1.2]")}
      >
        {children}
      </div>
    </PortalShell>
  );
}
