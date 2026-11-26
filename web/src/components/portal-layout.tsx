import { useState, type ReactNode } from "react";
import { NavLink } from "react-router";
import { MenuIcon } from "lucide-react";
import { Brand, IdentityStrip } from "@/components/brand";
import { Eyebrow, Tag } from "@/components/typography";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { cn } from "@/lib/utils";

export type NavItem = { label: string; to: string };

export type PortalNav = {
  label: string;
  items: NavItem[];
  note?: string;
};

export const SANDBOX_NOTICE = "Prototype. Ministry systems are sandboxed.";

export function PortalShell({
  header,
  footer = SANDBOX_NOTICE,
  children,
}: {
  header: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="flex min-h-svh flex-col">
      <IdentityStrip />
      {header}
      {children}
      <footer className="flex flex-wrap justify-between gap-2 border-t px-4 py-3 text-xs text-muted-foreground sm:px-8">
        {footer}
      </footer>
    </div>
  );
}

export function GovHeader({
  subtitle,
  leading,
  children,
  className,
}: {
  subtitle?: ReactNode;
  leading?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-4 py-3.5 sm:px-8",
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-2.5">
        {leading}
        <Brand />
        {subtitle && (
          <span className="hidden border-l border-border-strong pl-2.5 md:inline">{subtitle}</span>
        )}
      </div>
      {children && (
        <div className="ml-auto flex flex-1 flex-wrap items-center justify-end gap-x-4 gap-y-2">
          {children}
        </div>
      )}
    </header>
  );
}

export function Persona({ role, name }: { role?: string; name: string }) {
  return (
    <>
      {role && <Tag className="hidden sm:inline">{role}</Tag>}
      <span className="text-sm text-foreground">{name}</span>
    </>
  );
}

function SideNavLinks({ nav, onNavigate }: { nav: PortalNav; onNavigate?: () => void }) {
  return (
    <nav aria-label={nav.label} className="flex flex-col gap-0.5">
      <Eyebrow className="pb-2.5">{nav.label}</Eyebrow>
      {nav.items.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              "flex min-h-11 items-center",
              isActive
                ? "border-l-2 border-primary pl-3 font-semibold text-foreground hover:text-foreground"
                : "pl-3.5 text-body hover:text-foreground",
            )
          }
        >
          {item.label}
        </NavLink>
      ))}
      {nav.note && (
        <span className="pt-4 pr-3.5 text-xs leading-normal text-muted-foreground">{nav.note}</span>
      )}
    </nav>
  );
}

function MobileNav({ nav }: { nav: PortalNav }) {
  const [open, setOpen] = useState(false);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger
        render={
          <Button variant="outline" size="icon" aria-label="Open menu" className="lg:hidden" />
        }
      >
        <MenuIcon />
      </SheetTrigger>
      <SheetContent side="left" className="gap-6 p-6">
        <SheetHeader className="p-0">
          <SheetTitle>
            <Brand />
          </SheetTitle>
        </SheetHeader>
        <SideNavLinks nav={nav} onNavigate={() => setOpen(false)} />
      </SheetContent>
    </Sheet>
  );
}

export function Portal({
  nav,
  sidebar,
  subtitle,
  actions,
  footer,
  children,
}: {
  nav: PortalNav;
  sidebar?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <PortalShell
      footer={footer}
      header={
        <GovHeader subtitle={subtitle} leading={<MobileNav nav={nav} />}>
          {actions}
        </GovHeader>
      }
    >
      <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col lg:flex-row">
        {sidebar ?? (
          <aside className="hidden w-[248px] shrink-0 border-r py-6 pl-8 lg:block">
            <SideNavLinks nav={nav} />
          </aside>
        )}
        <main className="flex min-w-0 flex-1 flex-col gap-9 px-4 pt-8 pb-12 sm:px-6 lg:px-10">
          {children}
        </main>
      </div>
    </PortalShell>
  );
}
