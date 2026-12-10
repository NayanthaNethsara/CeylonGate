import {
  CarFrontIcon,
  CompassIcon,
  ListIcon,
  LogOutIcon,
  MessageSquareTextIcon,
  PanelLeftCloseIcon,
  PanelLeftOpenIcon,
  PlugZapIcon,
  RadioIcon,
  ShieldCheckIcon,
  SquarePenIcon,
  UnplugIcon,
  type LucideIcon,
} from "lucide-react";
import { useId } from "react";
import { NavLink } from "react-router";
import { cn } from "cn";
import { Button } from "@/components/ui/button";
import type { Stage, TripSummary } from "@/lib/api";

const STAGE_LABEL: Record<Stage, string> = {
  gather: "Planning",
  proposed: "Plan ready",
  awaiting_consent: "Awaiting your approval",
  booking: "Booking now",
  booked: "Booked",
};

type NavItem = { to: string; label: string; icon: LucideIcon; end: boolean };

const PLAN_ITEMS: NavItem[] = [{ to: "/", label: "Concierge", icon: CompassIcon, end: true }];
const FLEET_ITEMS: NavItem[] = [
  { to: "/fleet", label: "Book a ride", icon: CarFrontIcon, end: true },
  { to: "/fleet/rides", label: "My rides", icon: ListIcon, end: false },
  { to: "/fleet/feed", label: "Live feed", icon: RadioIcon, end: true },
];

/** Sun over two arches in copper on an ink tile: the Cinnamon mark (also the favicon). */
export function HorizonMark({ className }: { className?: string }) {
  const id = useId();
  return (
    <svg viewBox="0 0 32 32" aria-hidden="true" className={cn("size-8 shrink-0", className)}>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#f3c39a" />
          <stop offset="0.55" stopColor="#d98a5a" />
          <stop offset="1" stopColor="#a8552a" />
        </linearGradient>
      </defs>
      <rect width="32" height="32" rx="9" fill="#1c1714" />
      <path d="M7 14.5a9 9 0 0 1 18 0Z" fill={`url(#${id})`} />
      <path
        d="M7 17.5a9 9 0 0 0 18 0M10.5 17.5a5.5 5.5 0 0 0 11 0"
        fill="none"
        stroke={`url(#${id})`}
        strokeWidth="1.7"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** The Cinnamon wordmark: the name alone, set in the brand serif. */
export function Wordmark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "font-brand text-2xl leading-none font-semibold tracking-[-0.02em] [font-variation-settings:'opsz'_72,'SOFT'_50]",
        className,
      )}
    >
      Cinnamon
    </span>
  );
}

export function BrandMark({ className }: { className?: string }) {
  return <Wordmark className={cn("text-foreground", className)} />;
}

function NavPill({
  item,
  collapsed,
  onNavigate,
}: {
  item: NavItem;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      title={collapsed ? item.label : undefined}
      aria-label={collapsed ? item.label : undefined}
      className={({ isActive }) =>
        cn(
          "flex h-11 items-center gap-3 rounded-full text-[15px] transition-colors",
          collapsed ? "w-11 justify-center" : "px-4",
          isActive
            ? "bg-sidebar-accent font-semibold text-foreground"
            : "text-muted-foreground hover:bg-foreground/6 hover:text-foreground",
        )
      }
    >
      {({ isActive }) => (
        <>
          <Icon
            className={cn("size-5 shrink-0", isActive && "text-brand-ink")}
            aria-hidden="true"
          />
          {!collapsed && <span className="truncate">{item.label}</span>}
        </>
      )}
    </NavLink>
  );
}

/**
 * Chatbot-style navigation: a tinted surface with a panel toggle, a quiet new-trip row,
 * rounded nav pills and the current trip under "Recent". Collapses to an icon rail.
 */
export function AppSidebar({
  user,
  agentStatus,
  liveStream,
  trips,
  currentTripId,
  currentTripTitle,
  onOpenTrip,
  onNewTrip,
  onSignIn,
  onSignOut,
  onNavigate,
  collapsed = false,
  onToggleCollapse,
}: {
  user: { displayName: string; email?: string | null } | null;
  agentStatus: "online" | "offline" | "checking";
  liveStream: boolean;
  trips: TripSummary[];
  currentTripId?: string;
  currentTripTitle: string | null;
  onOpenTrip: (sessionId: string) => void;
  onNewTrip: () => void;
  onSignIn: () => void;
  onSignOut: () => void;
  onNavigate?: () => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}) {
  return (
    <div
      className={cn("flex h-full min-h-0 flex-col py-3", collapsed ? "items-center px-3" : "px-3")}
    >
      <div
        className={cn(
          "flex h-12 w-full shrink-0 items-center gap-2",
          collapsed ? "justify-center" : "justify-between pl-2",
        )}
      >
        {!collapsed && <BrandMark />}
        {onToggleCollapse && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Open sidebar" : "Close sidebar"}
            title={collapsed ? "Open sidebar" : "Close sidebar"}
            className="size-10 shrink-0 rounded-full text-muted-foreground hover:bg-foreground/6 hover:text-foreground"
          >
            {collapsed ? (
              <PanelLeftOpenIcon className="size-5" aria-hidden="true" />
            ) : (
              <PanelLeftCloseIcon className="size-5" aria-hidden="true" />
            )}
          </Button>
        )}
      </div>

      {/* A quiet action row, like a chatbot's "New chat": only the current page gets a fill. */}
      <button
        type="button"
        onClick={onNewTrip}
        aria-label={collapsed ? "New trip" : undefined}
        title={collapsed ? "New trip" : undefined}
        className={cn(
          "mt-4 flex h-11 shrink-0 items-center gap-3 rounded-full text-[15px] font-medium text-foreground transition-colors hover:bg-foreground/6",
          collapsed ? "w-11 justify-center" : "w-full px-4",
        )}
      >
        <SquarePenIcon className="size-5 shrink-0" aria-hidden="true" />
        {!collapsed && "New trip"}
      </button>

      <nav
        aria-label="Primary"
        className={cn(
          "scroll-thin mt-2 flex min-h-0 w-full flex-1 flex-col gap-1 overflow-y-auto *:shrink-0",
          collapsed ? "items-center" : "",
        )}
      >
        {PLAN_ITEMS.map((item) => (
          <NavPill key={item.to} item={item} collapsed={collapsed} onNavigate={onNavigate} />
        ))}

        {!collapsed && (
          <p className="mt-4 mb-1 px-4 text-sm font-medium text-muted-foreground">Vehicle fleet</p>
        )}
        {collapsed && <span aria-hidden="true" className="my-2 h-px w-6 bg-border" />}
        {FLEET_ITEMS.map((item) => (
          <NavPill key={item.to} item={item} collapsed={collapsed} onNavigate={onNavigate} />
        ))}

        {!collapsed && (
          <>
            <p className="mt-5 mb-1 px-4 text-sm font-medium text-muted-foreground">Your trips</p>
            {trips.length ? (
              trips.slice(0, 8).map((summary) => {
                const active = summary.session_id === currentTripId;
                return (
                  <button
                    key={summary.session_id}
                    type="button"
                    onClick={() => onOpenTrip(summary.session_id)}
                    aria-current={active ? "true" : undefined}
                    className={cn(
                      "flex items-center gap-3 rounded-full px-4 py-2.5 text-left text-sm transition-colors",
                      active ? "bg-sidebar-accent" : "hover:bg-foreground/6",
                    )}
                  >
                    <MessageSquareTextIcon
                      className="size-4 shrink-0 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium text-foreground">
                        {active && currentTripTitle ? currentTripTitle : summary.title}
                      </span>
                      <span className="block text-xs text-muted-foreground">
                        {STAGE_LABEL[summary.stage]}
                      </span>
                    </span>
                  </button>
                );
              })
            ) : (
              <p className="px-4 text-sm leading-relaxed text-muted-foreground">
                Your trips will appear here.
              </p>
            )}
          </>
        )}
      </nav>

      <div
        className={cn(
          "flex w-full shrink-0 flex-col gap-2 border-t border-sidebar-border pt-3",
          collapsed && "items-center",
        )}
      >
        <span
          title={
            collapsed ? (agentStatus === "offline" ? "Agent offline" : "Agent online") : undefined
          }
          className={cn(
            "inline-flex items-center gap-1.5 text-xs",
            !collapsed && "px-4",
            agentStatus === "online" && "text-success",
            agentStatus === "offline" && "text-destructive",
            agentStatus === "checking" && "text-muted-foreground",
          )}
        >
          {agentStatus === "offline" ? (
            <UnplugIcon className="size-3.5" aria-hidden="true" />
          ) : (
            <PlugZapIcon className="size-3.5" aria-hidden="true" />
          )}
          <span className={cn(collapsed && "sr-only")}>
            {agentStatus === "online"
              ? "Agent online"
              : agentStatus === "offline"
                ? "Agent offline"
                : "Checking agent…"}
          </span>
          {liveStream && !collapsed && (
            <span className="ml-2 inline-flex items-center gap-1.5 text-success">
              <RadioIcon className="size-3.5" aria-hidden="true" />
              Live stream
            </span>
          )}
        </span>

        {!collapsed && (
          <p className="px-4 text-xs leading-relaxed text-muted-foreground">
            Demo partner, outside government. Ministry systems are sandboxed.
          </p>
        )}

        {user && collapsed && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={onSignOut}
            aria-label="Sign out"
            title="Sign out"
            className="size-11 rounded-full text-muted-foreground"
          >
            <LogOutIcon aria-hidden="true" />
          </Button>
        )}

        {/* Account row stays last at a fixed height, so it never moves when the rail collapses. */}
        <div className="flex h-11 w-full items-center gap-1">
          {user ? (
            <div
              className={cn(
                "flex min-w-0 items-center gap-2.5",
                collapsed ? "w-full justify-center" : "flex-1 px-2",
              )}
              title={user.email ?? user.displayName}
            >
              <span
                aria-hidden="true"
                className="flex size-9 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground"
              >
                {user.displayName.charAt(0).toUpperCase()}
              </span>
              {collapsed ? (
                <span className="sr-only">{user.displayName}</span>
              ) : (
                <span className="min-w-0 leading-tight">
                  <span className="block truncate text-sm font-semibold text-foreground">
                    {user.displayName}
                  </span>
                  <span className="block truncate text-xs text-muted-foreground">Guest</span>
                </span>
              )}
            </div>
          ) : (
            <Button
              type="button"
              onClick={onSignIn}
              aria-label={collapsed ? "Sign in" : undefined}
              title={collapsed ? "Sign in" : undefined}
              className={cn("h-11 rounded-full", collapsed ? "mx-auto w-11 px-0" : "flex-1")}
            >
              <ShieldCheckIcon aria-hidden="true" />
              {!collapsed && "Sign in"}
            </Button>
          )}
          {user && !collapsed && (
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={onSignOut}
              aria-label="Sign out"
              title="Sign out"
              className="size-11 shrink-0 rounded-full text-muted-foreground"
            >
              <LogOutIcon aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}
