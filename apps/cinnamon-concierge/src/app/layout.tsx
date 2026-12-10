import { useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertCircleIcon, PanelLeftOpenIcon } from "lucide-react";
import { Navigate, Outlet, useLocation, useNavigate } from "react-router";
import { AppSidebar, BrandMark } from "@/components/app-sidebar";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { fetchConciergeHealth } from "@/lib/api";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";
import { ConciergeProvider, useConcierge } from "@/lib/concierge-context";
import { cn } from "cn";

export function AppLayout() {
  const auth = useStoredAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const health = useQuery({
    queryKey: ["health"],
    queryFn: fetchConciergeHealth,
    retry: false,
    refetchInterval: 10_000,
  });

  if (!auth) {
    // Every page plans or books for a guest, so sign-in comes first, on our own page.
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />;
  }

  const agentStatus = health.isError ? "offline" : health.data ? "online" : "checking";

  return (
    <ConciergeProvider
      onOpenSignIn={() => void navigate(`/login?next=${encodeURIComponent(location.pathname)}`)}
    >
      <Shell
        user={{ displayName: auth.displayName, email: auth.email }}
        agentStatus={agentStatus}
        liveStream={Boolean(health.data?.watching_events)}
        onSignIn={() => void navigate("/login")}
        alerts={
          health.isError && (
            <div className="flex flex-col gap-2 px-4 pt-3 sm:px-6">
              <Alert variant="destructive" className="mx-auto max-w-3xl">
                <AlertCircleIcon aria-hidden="true" />
                <AlertDescription>
                  The Cinnamon agent service is unavailable. Start it with make dev-hotel-agent.
                </AlertDescription>
              </Alert>
            </div>
          )
        }
      />
    </ConciergeProvider>
  );
}

const SIDEBAR_KEY = "cg-sidebar-collapsed";

/** The visual frame: Gemini-style sidebar (drawer on mobile), peach stage and routed content. */
function Shell({
  user,
  agentStatus,
  liveStream,
  onSignIn,
  alerts,
}: {
  user: { displayName: string; email?: string | null } | null;
  agentStatus: "online" | "offline" | "checking";
  liveStream: boolean;
  onSignIn: () => void;
  alerts: ReactNode;
}) {
  const navigate = useNavigate();
  const { trip, trips, sessionId, openTrip, resetTrip } = useConcierge();
  const [navOpen, setNavOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_KEY) === "1";
    } catch {
      return false;
    }
  });

  function toggleCollapsed() {
    setCollapsed((current) => {
      const next = !current;
      try {
        localStorage.setItem(SIDEBAR_KEY, next ? "1" : "0");
      } catch {
        // Storage unavailable: the choice lasts for this visit only.
      }
      return next;
    });
  }

  function startNewTrip() {
    resetTrip();
    setNavOpen(false);
    void navigate("/");
    requestAnimationFrame(() => document.getElementById("concierge-input")?.focus());
  }

  const sidebarProps = {
    user,
    agentStatus,
    liveStream,
    trips,
    currentTripId: sessionId,
    currentTripTitle: trip?.title ?? null,
    onOpenTrip: (id: string) => {
      openTrip(id);
      setNavOpen(false);
      void navigate("/");
    },
    onNewTrip: startNewTrip,
    onSignIn: () => {
      setNavOpen(false);
      onSignIn();
    },
    onSignOut: clearStoredAuth,
  };

  return (
    <div className="relative isolate flex h-dvh min-h-0 w-full overflow-hidden">
      <div className="app-backdrop" aria-hidden="true" />
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-full focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground focus:shadow-lg"
      >
        Skip to main content
      </a>

      <aside
        aria-label="Sidebar"
        className={cn(
          "hidden shrink-0 transition-[width] duration-300 ease-out lg:block",
          collapsed ? "w-[72px]" : "w-72",
        )}
      >
        <AppSidebar {...sidebarProps} collapsed={collapsed} onToggleCollapse={toggleCollapsed} />
      </aside>

      <Sheet open={navOpen} onOpenChange={setNavOpen}>
        <SheetContent side="left" title="Navigation" className="bg-popover">
          <AppSidebar
            {...sidebarProps}
            onNavigate={() => setNavOpen(false)}
            onToggleCollapse={() => setNavOpen(false)}
          />
        </SheetContent>
      </Sheet>

      <div className="peach-stage flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden lg:my-2 lg:mr-2 lg:rounded-3xl">
        <header className="flex h-14 shrink-0 items-center gap-2 px-3 lg:hidden">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            aria-label="Open navigation"
            onClick={() => setNavOpen(true)}
            className="rounded-full"
          >
            <PanelLeftOpenIcon className="size-5" aria-hidden="true" />
          </Button>
          <BrandMark />
        </header>

        {alerts}

        <div id="main-content" tabIndex={-1} className="flex min-h-0 flex-1 flex-col outline-none">
          <Outlet />
        </div>
      </div>
    </div>
  );
}
