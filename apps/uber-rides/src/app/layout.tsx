import { useMutation, useQuery } from "@tanstack/react-query";
import {
  CarFrontIcon,
  HistoryIcon,
  Loader2Icon,
  LogOutIcon,
  RadioIcon,
  ShieldCheckIcon,
} from "lucide-react";
import { NavLink, Outlet } from "react-router";
import { ThemeToggle } from "@/components/theme-toggle";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { demoLogin, fetchAgentHealth, listRides } from "@/lib/api";
import { POLL_MS, setToken, useToken } from "@/lib/session";

const NAV = [
  { to: "/", label: "Book a ride", icon: CarFrontIcon, end: true },
  { to: "/rides", label: "My rides", icon: HistoryIcon, end: false },
  { to: "/feed", label: "Live feed", icon: RadioIcon, end: false },
  { to: "/access", label: "Access", icon: ShieldCheckIcon, end: false },
];

export function AppLayout() {
  const token = useToken();

  const health = useQuery({
    queryKey: ["agent-health"],
    queryFn: fetchAgentHealth,
    refetchInterval: POLL_MS,
  });

  const rides = useQuery({
    queryKey: ["rides", token],
    queryFn: () => listRides(token!),
    enabled: Boolean(token),
    refetchInterval: POLL_MS,
  });

  const watching = Boolean(health.data?.watching_events);
  const streamLabel = health.isError
    ? "Ride agent not reachable"
    : watching
      ? "Listening to CeylonGate"
      : "Event stream connecting";

  return (
    <div className="flex min-h-dvh flex-col bg-background lg:flex-row">
      <aside className="flex shrink-0 flex-col border-b border-sidebar-border bg-sidebar text-sidebar-foreground lg:sticky lg:top-0 lg:h-dvh lg:w-64 lg:border-r lg:border-b-0">
        <div className="flex items-center justify-between gap-3 px-4 py-4 lg:px-5 lg:py-6">
          <div className="flex items-center gap-3">
            <span className="bg-primary px-2.5 py-1 text-xl font-bold tracking-tight text-primary-foreground">
              Uber
            </span>
            <span className="text-xs leading-tight text-muted-foreground">
              Sri Lanka
              <br />
              timed by CeylonGate
            </span>
          </div>
          <div className="lg:hidden">
            <ThemeToggle />
          </div>
        </div>

        {token && (
          <nav
            aria-label="Main"
            className="flex gap-1 overflow-x-auto px-3 pb-3 lg:flex-1 lg:flex-col lg:overflow-visible lg:pb-0"
          >
            {NAV.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  cn(
                    "flex shrink-0 items-center gap-3 px-3 py-2 text-sm font-medium transition-colors",
                    isActive
                      ? "bg-sidebar-accent text-sidebar-accent-foreground"
                      : "text-muted-foreground hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
                  )
                }
              >
                <Icon className="size-4" aria-hidden="true" />
                {label}
                {to === "/rides" && rides.data && rides.data.length > 0 && (
                  <span className="ml-auto bg-primary px-1.5 text-[11px] text-primary-foreground tabular-nums">
                    {rides.data.length}
                  </span>
                )}
              </NavLink>
            ))}
          </nav>
        )}

        <div className="hidden flex-col gap-3 border-t border-sidebar-border px-5 py-4 text-xs lg:mt-auto lg:flex">
          <p className="flex items-center gap-2 text-muted-foreground">
            <span
              aria-hidden="true"
              className={cn("size-2", watching ? "bg-success" : "bg-muted-foreground")}
            />
            {streamLabel}
          </p>
          {token && (
            <p className="text-muted-foreground">
              Signed in as <span className="font-medium text-foreground">Anna Müller</span>
            </p>
          )}
          <div className="flex items-center gap-2">
            <ThemeToggle />
            {token && (
              <Button variant="ghost" size="sm" onClick={() => setToken(null)}>
                <LogOutIcon aria-hidden="true" />
                Sign out
              </Button>
            )}
          </div>
        </div>
      </aside>

      <main className="mx-auto flex w-full max-w-5xl min-w-0 flex-1 flex-col gap-4 px-4 py-6 sm:px-6 lg:py-8">
        {token ? <Outlet /> : <SignIn />}
      </main>
    </div>
  );
}

function SignIn() {
  const signIn = useMutation({
    mutationFn: demoLogin,
    onSuccess: (login) => setToken(login.access_token),
  });

  return (
    <Card className="max-w-lg">
      <CardHeader>
        <CardTitle>Where to?</CardTitle>
        <CardDescription>
          Sign in as the demo rider to book a station drop-off or a safari transfer, and to see
          rides a hotel booked for you.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Button onClick={() => signIn.mutate()} disabled={signIn.isPending}>
          {signIn.isPending && <Loader2Icon className="animate-spin" aria-hidden="true" />}
          Sign in as Anna
        </Button>
        {signIn.error && (
          <Alert variant="destructive">
            <AlertDescription>{signIn.error.message}</AlertDescription>
          </Alert>
        )}
      </CardContent>
    </Card>
  );
}
