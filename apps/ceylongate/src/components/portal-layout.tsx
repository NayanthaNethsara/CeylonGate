import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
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
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

export type NavItem = { label: string; to: string; icon?: LucideIcon };

export type PortalNav = {
  label: string;
  items: NavItem[];
  note?: string;
};

export const SANDBOX_NOTICE = "Prototype. Ministry systems are sandboxed.";

export function SkipToContent() {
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

function SiteFooter({
  hasBackdrop = false,
  children,
}: {
  hasBackdrop?: boolean;
  children: ReactNode;
}) {
  return (
    <footer
      className={cn(
        "relative z-10 flex flex-wrap justify-between gap-2 px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom,0px))] text-xs sm:px-6",
        hasBackdrop
          ? "border-0 bg-transparent text-white/90 [text-shadow:0_1px_2px_rgb(0_0_0/0.65)]"
          : "border-t border-border/35 text-muted-foreground",
      )}
    >
      {children}
    </footer>
  );
}

export function PortalShell({
  header,
  footer,
  backdrop,
  viewportFit = false,
  children,
}: {
  header: ReactNode;
  footer?: ReactNode;
  backdrop?: ReactNode;
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <div
      className={cn(
        "relative isolate flex min-h-dvh flex-col",
        // App-like pages (chat) fill exactly one screen; their own panes scroll.
        viewportFit &&
          "[@media(min-height:480px)]:h-dvh [@media(min-height:480px)]:overflow-hidden",
      )}
    >
      {backdrop}
      <SkipToContent />
      <IdentityStrip />
      {header}
      {children}
      <SiteFooter hasBackdrop={Boolean(backdrop)}>{footer ?? t("common.sandboxNotice")}</SiteFooter>
    </div>
  );
}

export function GovHeader({
  subtitle,
  nav,
  children,
  className,
}: {
  subtitle?: ReactNode;
  /** Primary navigation: its own full-width row on small screens, inline from lg up. */
  nav?: ReactNode;
  children?: ReactNode;
  className?: string;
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
      {nav}
      <div className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
        {children}
      </div>
    </header>
  );
}

export function Persona({ role, name }: { role?: string; name: string }) {
  const auth = useStoredAuth();
  return (
    <div className="hidden max-w-xs min-w-0 items-center gap-2 border border-border/60 bg-muted/60 px-3 py-1 sm:flex xl:max-w-md">
      {role && (
        <Badge variant="secondary" className="hidden h-5 px-2 text-[10px] sm:inline-flex">
          {role}
        </Badge>
      )}
      <span className="truncate text-xs font-medium text-foreground">
        {name || auth?.displayName}
      </span>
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
  viewportFit = false,
  children,
}: {
  nav: PortalNav;
  subtitle?: ReactNode;
  actions?: ReactNode;
  footer?: ReactNode;
  /** App-like pages (chat) fill exactly one screen on desktop; their own panes scroll. */
  viewportFit?: boolean;
  children: ReactNode;
}) {
  const { t } = useI18n();
  return (
    <SidebarProvider>
      <SkipToContent />
      <PortalSidebar nav={nav} />
      <SidebarInset
        id="main-content"
        tabIndex={-1}
        className={cn(viewportFit && "lg:h-dvh lg:overflow-hidden")}
      >
        <IdentityStrip />
        <header className="sticky top-0 z-20 flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-border/60 bg-background/95 px-4 py-2.5 backdrop-blur-md sm:px-6">
          <SidebarTrigger />
          <Separator orientation="vertical" className="h-4" />
          <span className="md:hidden">
            <Brand />
          </span>
          {subtitle && (
            <span className="hidden min-w-0 flex-1 basis-0 truncate xl:block">{subtitle}</span>
          )}
          <div className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-2">
            {actions}
          </div>
        </header>
        <div
          className={cn(
            "mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-5 px-4 py-4 sm:px-6",
            viewportFit && "gap-4 lg:min-h-0",
          )}
        >
          {children}
        </div>
        <SiteFooter>{footer ?? t("common.sandboxNotice")}</SiteFooter>
      </SidebarInset>
    </SidebarProvider>
  );
}
