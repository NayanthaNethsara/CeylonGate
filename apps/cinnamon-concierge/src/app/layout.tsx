import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircleIcon,
  CarFrontIcon,
  CompassIcon,
  ListIcon,
  LogOutIcon,
  RadioIcon,
  ShieldCheckIcon,
} from "lucide-react";
import { NavLink, Outlet } from "react-router";
import { SignInDialog } from "@/components/sign-in-dialog";
import { ThemeToggle } from "@/components/theme-toggle";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { fetchConciergeHealth } from "@/lib/api";
import {
  clearStoredAuth,
  isWso2Configured,
  signInDemoGuest,
  startOAuthLogin,
  useStoredAuth,
} from "@/lib/auth";
import { ConciergeProvider } from "@/lib/concierge-context";
import { formatAuthError } from "@/lib/errors";
import { cn } from "@/lib/utils";

const NAV_ITEMS = [
  { to: "/", label: "Concierge", icon: CompassIcon, end: true },
  { to: "/fleet", label: "Book a ride", icon: CarFrontIcon, end: true },
  { to: "/fleet/rides", label: "My rides", icon: ListIcon, end: false },
  { to: "/fleet/feed", label: "Live feed", icon: RadioIcon, end: true },
];

export function AppLayout() {
  const auth = useStoredAuth();
  const [signInOpen, setSignInOpen] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const identityServerReady = isWso2Configured();

  const health = useQuery({
    queryKey: ["health"],
    queryFn: fetchConciergeHealth,
    retry: false,
    refetchInterval: 10_000,
  });

  async function continueToSignIn() {
    setSignInOpen(false);
    setAuthError(null);
    try {
      await startOAuthLogin(window.location.pathname || "/");
    } catch (err) {
      setAuthError(formatAuthError(err, "Could not start sign-in."));
    }
  }

  async function continueAsDemoGuest() {
    setSignInOpen(false);
    setAuthError(null);
    try {
      await signInDemoGuest();
    } catch (err) {
      setAuthError(formatAuthError(err, "Demo sign-in failed."));
    }
  }

  return (
    <ConciergeProvider onOpenSignIn={() => setSignInOpen(true)}>
      <div className="flex min-h-dvh flex-col">
        <a
          href="#main-content"
          className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:bg-primary focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-primary-foreground focus:shadow-lg"
        >
          Skip to main content
        </a>
        <div
          aria-hidden="true"
          className="h-[3px] w-full bg-gradient-to-r from-identity via-identity-accent to-primary"
        />
        <header className="sticky top-0 z-20 border-b border-border/60 bg-background/95 backdrop-blur-md">
          <div className="mx-auto flex w-full max-w-screen-2xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
            <div className="flex flex-wrap items-center gap-4">
              <div className="flex items-center gap-3">
                <span className="flex size-9 items-center justify-center bg-primary text-primary-foreground">
                  <CompassIcon className="size-5" aria-hidden="true" />
                </span>
                <div>
                  <h1 className="text-[15px] font-semibold tracking-[-0.015em]">
                    Cinnamon Life Concierge
                  </h1>
                  <p className="text-xs text-muted-foreground">
                    Sri Lanka travel &amp; vehicle fleet
                  </p>
                </div>
              </div>
              <nav aria-label="Primary" className="flex flex-wrap items-center gap-1">
                {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    className={({ isActive }) =>
                      cn(
                        "inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium transition-colors",
                        isActive
                          ? "bg-primary text-primary-foreground"
                          : "text-muted-foreground hover:bg-muted hover:text-foreground",
                      )
                    }
                  >
                    <Icon className="size-3.5" aria-hidden="true" />
                    {label}
                  </NavLink>
                ))}
              </nav>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {health.data?.watching_events && (
                <Badge variant="outline" className="border-success/40 text-success">
                  <span aria-hidden="true" className="size-1.5 rounded-full bg-success" />
                  Live stream
                </Badge>
              )}
              {auth ? (
                <>
                  <Badge variant="secondary" title={auth.email ?? auth.displayName}>
                    <span aria-hidden="true" className="size-1.5 rounded-full bg-success" />
                    <span className="max-w-36 truncate">{auth.displayName}</span>
                  </Badge>
                  <Button type="button" variant="ghost" size="sm" onClick={clearStoredAuth}>
                    <LogOutIcon aria-hidden="true" />
                    Sign out
                  </Button>
                </>
              ) : (
                <Button type="button" size="sm" onClick={() => setSignInOpen(true)}>
                  <ShieldCheckIcon aria-hidden="true" />
                  Sign in
                </Button>
              )}
              <ThemeToggle />
            </div>
          </div>
        </header>

        {(health.isError || authError) && (
          <div className="mx-auto w-full max-w-screen-2xl px-4 pt-3 sm:px-6">
            {health.isError && (
              <Alert variant="destructive">
                <AlertCircleIcon aria-hidden="true" />
                <AlertDescription>
                  The Cinnamon agent service is unavailable. Start it with make dev-hotel-agent.
                </AlertDescription>
              </Alert>
            )}
            {authError && (
              <Alert variant="destructive">
                <AlertCircleIcon aria-hidden="true" />
                <AlertDescription>{authError}</AlertDescription>
              </Alert>
            )}
          </div>
        )}

        <div id="main-content" tabIndex={-1} className="flex min-h-0 flex-1 flex-col">
          <Outlet />
        </div>

        <footer className="border-t border-border/35 px-4 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom,0px))] text-xs text-muted-foreground sm:px-6">
          Demo partner, outside government. Ministry systems are sandboxed.
        </footer>

        <SignInDialog
          open={signInOpen}
          onOpenChange={setSignInOpen}
          onConfirm={() => void continueToSignIn()}
          onDemoSignIn={() => void continueAsDemoGuest()}
          identityServerReady={identityServerReady}
        />
      </div>
    </ConciergeProvider>
  );
}
