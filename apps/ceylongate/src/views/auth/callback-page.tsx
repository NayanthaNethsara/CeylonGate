import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Loader2Icon } from "lucide-react";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { clearStoredAuth, completeRedirectLogin, consumeReturnTo } from "@/lib/auth";
import { formatAuthError } from "@/lib/errors";
import { isConsentPath, resolvePostLoginPath, resolveSessionIdentity } from "@/lib/session";

export function AuthCallbackPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [searchParams] = useSearchParams();
  const [exchangeError, setExchangeError] = useState<string | null>(null);

  const rawProviderError = searchParams.get("error_description") ?? searchParams.get("error");
  const providerError = rawProviderError ? formatAuthError(rawProviderError) : null;
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const validationError =
    providerError ?? (!code || !state ? "Missing authorization code or state." : null);

  useEffect(() => {
    if (validationError || !code || !state) {
      return;
    }
    let cancelled = false;
    completeRedirectLogin(code, state)
      .then(async (auth) => {
        const returnTo = consumeReturnTo("");
        if (isConsentPath(returnTo)) {
          if (cancelled) return;
          queryClient.clear();
          navigate(returnTo, { replace: true });
          return;
        }
        const identity = await resolveSessionIdentity(auth.accessToken, auth.idToken);
        if (cancelled) return;
        if (identity.kind === "unassigned") {
          clearStoredAuth();
          setExchangeError(
            "This account does not have a Citizen, Government Staff, or Partner role in CeylonGate.",
          );
          return;
        }
        queryClient.clear();
        queryClient.setQueryData(["session-identity", auth.accessToken, auth.idToken], identity);
        navigate(resolvePostLoginPath(identity, returnTo), { replace: true });
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setExchangeError(formatAuthError(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [code, navigate, queryClient, state, validationError]);

  const error = validationError ?? exchangeError;

  return (
    <PortalShell header={<GovHeader />}>
      <main className="flex flex-1 items-center justify-center p-6">
        <Card className="w-full max-w-md">
          <CardHeader>
            <CardTitle>Signing you in</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {error ? (
              <>
                <Alert variant="destructive">
                  <AlertTitle>Sign-in failed</AlertTitle>
                  <AlertDescription>{error}</AlertDescription>
                </Alert>
                <Link to="/login" className={buttonVariants()}>
                  Try again
                </Link>
              </>
            ) : (
              <p className="flex items-center gap-2 text-muted-foreground">
                <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
                Completing sign-in with the government identity server…
              </p>
            )}
          </CardContent>
        </Card>
      </main>
    </PortalShell>
  );
}
