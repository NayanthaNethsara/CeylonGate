import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { NavLink, useLocation } from "react-router";
import { Brand, IdentityStrip } from "@/components/brand";
import { ThemeToggle } from "@/components/theme-toggle";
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
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

export type NavItem = { label: string; to: string; icon?: LucideIcon };

export type PortalNav = {
  label: string;
  items: NavItem[];
  note?: string;
};

export const SANDBOX_NOTICE = "Prototype. Ministry systems are sandboxed.";

function SkipToContent() {
  const { t } = useI18n();
  return (
    <a
      href="#main-content"
      className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground focus:shadow-lg"
    >
      {t("common.skipToContent")}
    </a>
  );
}

function SiteFooter({ children }: { children: ReactNode }) {
  return (
    <footer className="flex flex-wrap justify-between gap-2 border-t border-border/35 px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom,0px))] text-xs text-muted-foreground sm:px-6">
      {children}
    </footer>
  );
}

export function PortalShell({
  header,
  footer,
  viewportFit = false,
  children,
}: {
  header: ReactNode;
  footer?: ReactNode;
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <div
      className={cn(
        "flex min-h-dvh flex-col",
        // App-like pages (chat) fill exactly one screen; their own panes scroll.
        viewportFit &&
          "[@media(min-height:480px)]:h-dvh [@media(min-height:480px)]:overflow-hidden",
      )}
    >
      <SkipToContent />
      <IdentityStrip />
      {header}
      {children}
      <SiteFooter>{footer ?? t("common.sandboxNotice")}</SiteFooter>
    </div>
  );
}

export function GovHeader({
  subtitle,
  children,
  className,
  showThemeToggle = true,
}: {
  subtitle?: ReactNode;
  children?: ReactNode;
  className?: string;
  /** Portals with their own settings page can hide the header theme button. */
  showThemeToggle?: boolean;
}) {
  return (
    <header
      className={cn(
        "sticky top-0 z-20 flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-border/60 bg-background/95 px-4 py-2.5 backdrop-blur-md sm:px-6",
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
      <div className="ml-auto flex flex-1 flex-wrap items-center justify-end gap-x-3 gap-y-2">
        {children}
        {showThemeToggle && <ThemeToggle />}
      </div>
    </header>
  );
}

export function Persona({ role, name }: { role?: string; name: string }) {
  const auth = useStoredAuth();
  return (
    <div className="flex items-center gap-2 border border-border/60 bg-muted/60 px-3 py-1">
      {role && (
        <Badge variant="secondary" className="hidden h-5 px-2 text-[10px] sm:inline-flex">
          {role}
        </Badge>
      )}
      <span className="text-xs font-medium text-foreground">{name || auth?.displayName}</span>
    </div>
  );
}

function PortalSidebar({ nav }: { nav: PortalNav }) {
  const { pathname } = useLocation();
  const { setOpenMobile } = useSidebar();

  return (
    <Sidebar>
      <SidebarHeader className="px-4 py-3.5">
        <Brand />
      </SidebarHeader>
      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>{nav.label}</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {nav.items.map((item) => {
                const Icon = item.icon;
                return (
                  <SidebarMenuItem key={item.to}>
                    <SidebarMenuButton
                      isActive={pathname === item.to}
                      render={<NavLink to={item.to} end onClick={() => setOpenMobile(false)} />}
                    >
                      {Icon && <Icon aria-hidden="true" />}
                      <span>{item.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                );
              })}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>
      {nav.note && (
        <SidebarFooter>
          <p className="px-2 pb-1 text-xs leading-normal text-muted-foreground">{nav.note}</p>
        </SidebarFooter>
      )}
    </Sidebar>
  );
}

export function Portal({
  nav,
  subtitle,
  actions,
  footer,
  children,
}: {
  nav: PortalNav;
  subtitle?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <SidebarProvider>
      <SkipToContent />
      <PortalSidebar nav={nav} />
      <SidebarInset id="main-content" tabIndex={-1}>
        <IdentityStrip />
        <header className="sticky top-0 z-20 flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-border/60 bg-background/95 px-4 py-2.5 backdrop-blur-md sm:px-6">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="md:hidden">
            <Brand />
          </span>
          {subtitle && <span className="hidden min-w-0 md:inline">{subtitle}</span>}
          <div className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
            {actions}
            <ThemeToggle />
          </div>
        </header>
        <div className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-4 sm:px-6">
          {children}
        </div>
        <SiteFooter>{footer ?? t("common.sandboxNotice")}</SiteFooter>
      </SidebarInset>
    </SidebarProvider>
  );
}
