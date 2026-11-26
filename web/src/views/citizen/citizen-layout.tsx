import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Segmented } from "@/components/segmented";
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
          className="py-3"
          subtitle={
            <span lang="si" className="text-[13px] text-muted-foreground">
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
                  cn(
                    "flex min-h-11 shrink-0 items-center px-3.5",
                    isActive
                      ? "border-b-2 border-primary font-semibold text-foreground hover:text-foreground"
                      : "text-body hover:text-foreground",
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
            <a href="#help" className="flex min-h-11 shrink-0 items-center px-3.5 text-body">
              උදව්
            </a>
          </nav>
          <Segmented label="Language" options={languages} value={language} onChange={setLanguage} />
          <button
            type="button"
            aria-label="Larger text"
            aria-pressed={largeText}
            onClick={() => setLargeText(!largeText)}
            className={cn(
              "min-h-10 min-w-11 border text-base",
              largeText
                ? "border-foreground bg-foreground text-background"
                : "border-border-strong text-foreground hover:bg-muted",
            )}
          >
            A+
          </button>
          <span className="hidden text-sm text-foreground sm:inline">
            Nimal Perera · NIC ••••342V
          </span>
        </GovHeader>
      }
    >
      <div lang="si" className={cn("flex flex-1 flex-col", largeText && "[zoom:1.15]")}>
        {children}
      </div>
    </PortalShell>
  );
}
