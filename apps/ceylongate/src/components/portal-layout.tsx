import type { ReactNode } from "react";
import { NavLink, useLocation } from "react-router";
import { Brand, IdentityStrip } from "@/components/brand";
import { Badge } from "@/components/ui/badge";
import { Separator } from "@/components/ui/separator";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
  useSidebar,
} from "@/components/ui/sidebar";
import { useStoredAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

export type NavItem = { label: string; to: string };

export type PortalNav = {
  label: string;
  items: NavItem[];
  note?: string;
};

export const SANDBOX_NOTICE = "Prototype. Ministry systems are sandboxed.";

function SiteFooter({ children }: { children: ReactNode }) {
  return (
    <footer className="flex flex-wrap justify-between gap-2 border-t px-4 py-3 text-xs text-muted-foreground sm:px-6">
      {children}
    </footer>
  );
}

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
      <SiteFooter>{footer}</SiteFooter>
    </div>
  );
}

export function GovHeader({
  subtitle,
  children,
  className,
}: {
  subtitle?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-4 py-3 sm:px-6",
        className,
      )}
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <Brand />
        {subtitle && (
          <>
            <Separator orientation="vertical" className="hidden h-4 md:block" />
            <span className="hidden md:inline">{subtitle}</span>
          </>
        )}
      </div>
      {children && (
        <div className="ml-auto flex flex-1 flex-wrap items-center justify-end gap-x-3 gap-y-2">
          {children}
        </div>
      )}
    </header>
  );
}

export function Persona({ role, name }: { role?: string; name: string }) {
  const auth = useStoredAuth();
  return (
    <>
      {role && (
        <Badge variant="secondary" className="hidden sm:inline-flex">
          {role}
        </Badge>
      )}
      <span className="text-xs text-foreground">{auth?.displayName ?? name}</span>
    </>
  );
}

function PortalSidebar({ nav }: { nav: PortalNav }) {
  const { pathname } = useLocation();
  const { setOpenMobile } = useSidebar();

  return (
    <Sidebar>
      <IdentityStrip />
      <SidebarHeader className="px-4 py-3">
        <Brand />
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>{nav.label}</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {nav.items.map((item) => (
                <SidebarMenuItem key={item.to}>
                  <SidebarMenuButton
                    isActive={pathname === item.to}
                    render={<NavLink to={item.to} end onClick={() => setOpenMobile(false)} />}
                  >
                    <span>{item.label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      {nav.note && (
        <SidebarFooter>
          <p className="px-2 text-xs leading-normal text-muted-foreground">{nav.note}</p>
        </SidebarFooter>
      )}
    </Sidebar>
  );
}

export function Portal({
  nav,
  subtitle,
  actions,
  footer = SANDBOX_NOTICE,
  children,
}: {
  nav: PortalNav;
  subtitle?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  return (
    <SidebarProvider>
      <PortalSidebar nav={nav} />
      <SidebarInset>
        <IdentityStrip />
        <header className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b px-4 py-3 sm:px-6">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="md:hidden">
            <Brand />
          </span>
          {subtitle && <span className="hidden min-w-0 md:inline">{subtitle}</span>}
          <div className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
            {actions}
          </div>
        </header>
        <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-6 px-4 py-6 sm:px-6">
          {children}
        </div>
        <SiteFooter>{footer}</SiteFooter>
      </SidebarInset>
    </SidebarProvider>
  );
}
