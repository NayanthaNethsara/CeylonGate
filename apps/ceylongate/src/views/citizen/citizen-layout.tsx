import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { Toggle } from "@/components/ui/toggle";
import { maskNic } from "@/lib/format";
import { useMe } from "@/lib/queries";
import { cn } from "@/lib/utils";

export type CitizenLanguage = "si" | "ta" | "en";

const primaryPages = [
  { label: "Book Travel", to: "/citizen/book", end: true },
  { label: "Bookings & Permits", to: "/citizen/bookings", end: true },
  { label: "Privacy & Data", to: "/citizen/privacy", end: true },
  { label: "Assistant", to: "/citizen", end: true },
];

const languages: { value: CitizenLanguage; label: string; lang: string }[] = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "EN", lang: "en" },
];

export function CitizenLayout({
  language,
  onLanguageChange,
  footer = SANDBOX_NOTICE,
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

  const lockViewport = viewportFit && !largeText;

  const header = (
    <GovHeader>
      <nav
        aria-label="Primary"
        className="order-last w-full border-t border-border/50 pt-2 lg:order-none lg:mr-auto lg:ml-4 lg:w-auto lg:border-t-0 lg:pt-0"
      >
        <ul className="flex flex-wrap items-center gap-x-6 gap-y-1">
          {primaryPages.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "inline-flex items-center border-b-2 py-1 text-sm font-medium whitespace-nowrap transition-colors",
                    isActive
                      ? "border-primary text-foreground"
                      : "border-transparent text-muted-foreground hover:text-foreground",
                  )
                }
              >
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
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
          {me.name} · <span className="font-mono text-muted-foreground">NIC {maskNic(me.nic)}</span>
        </span>
      )}
      <SignOutButton />
    </GovHeader>
  );

  const body = (
    <div
      lang={activeLanguage}
      className={cn("flex min-h-0 flex-1 flex-col", largeText && "[zoom:1.2]")}
    >
      {children}
    </div>
  );

  return (
    <PortalShell viewportFit={lockViewport} footer={footer} header={header}>
      {body}
    </PortalShell>
  );
}
