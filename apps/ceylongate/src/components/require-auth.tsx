import { useEffect } from "react";
import { Navigate, Outlet, useLocation } from "react-router";
import { Loader2Icon } from "lucide-react";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { SignOutButton } from "@/components/sign-out-button";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError } from "@/lib/api";
import { clearStoredAuth, useStoredAuth } from "@/lib/auth";
import { useSessionIdentity } from "@/lib/queries";
import { canAccessRoute } from "@/lib/session";

export function RequireAuth() {
  const auth = useStoredAuth();
  const location = useLocation();
  const identityQuery = useSessionIdentity();
  const isUnauthorized =
    identityQuery.error instanceof ApiError && identityQuery.error.status === 401;

  useEffect(() => {
    if (isUnauthorized) {
      clearStoredAuth();
    }
  }, [isUnauthorized]);

  if (!auth || isUnauthorized) {
    const returnTo = encodeURIComponent(`${location.pathname}${location.search}`);
    return <Navigate to={`/login?returnTo=${returnTo}`} replace />;
  }

  if (identityQuery.isPending) {
    return (
      <PortalShell header={<GovHeader />}>
        <main className="flex flex-1 items-center justify-center p-6">
          <Card className="w-full max-w-md">
            <CardContent className="flex items-center gap-2 py-6 text-sm text-muted-foreground">
              <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
              Verifying your account and permissions…
            </CardContent>
          </Card>
        </main>
      </PortalShell>
    );
  }

  if (identityQuery.isError) {
    return (
      <PortalShell header={<GovHeader />}>
        <main className="flex flex-1 items-center justify-center p-6">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Could not verify session</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Alert variant="destructive">
                <AlertDescription>
                  {identityQuery.error instanceof Error
                    ? identityQuery.error.message
                    : "Could not load your account role."}
                </AlertDescription>
              </Alert>
              <div className="flex items-center gap-2">
                <Button type="button" onClick={() => void identityQuery.refetch()}>
                  Retry
                </Button>
                <SignOutButton />
              </div>
            </CardContent>
          </Card>
        </main>
      </PortalShell>
    );
  }

  const identity = identityQuery.data;
  if (identity.kind === "unassigned") {
    return (
      <PortalShell header={<GovHeader />}>
        <main className="flex flex-1 items-center justify-center p-6">
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Access not assigned</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Alert variant="destructive">
                <AlertTitle>No CeylonGate portal role found</AlertTitle>
                <AlertDescription>
                  This account is signed in, but is not registered as a Citizen, Government Staff
                  member, or Partner user. If you are a hotel guest, sign in at Cinnamon Concierge.
                </AlertDescription>
              </Alert>
              <SignOutButton />
            </CardContent>
          </Card>
        </main>
      </PortalShell>
    );
  }

  if (!canAccessRoute(identity, location.pathname)) {
    return <Navigate to={identity.home} replace />;
  }

  return <Outlet />;
}
