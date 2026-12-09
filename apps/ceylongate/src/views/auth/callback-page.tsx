import { useEffect, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Loader2Icon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { clearStoredAuth, completeRedirectLogin, consumeReturnTo } from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";
import { isConsentPath, resolvePostLoginPath, resolveSessionIdentity } from "@/lib/session";
import { AuthCard, AuthHeading, AuthLayout } from "@/views/login/auth-shell";

export function AuthCallbackPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { t, localizeAuthError } = useI18n();
  const [searchParams] = useSearchParams();
  const [exchangeError, setExchangeError] = useState<string | null>(null);

  const rawProviderError = searchParams.get("error_description") ?? searchParams.get("error");
  const providerError = rawProviderError ? localizeAuthError(rawProviderError) : null;
  const code = searchParams.get("code");
  const state = searchParams.get("state");
  const validationError = providerError ?? (!code || !state ? t("errors.auth.missingCode") : null);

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
          setExchangeError(t("errors.auth.unassigned"));
          return;
        }
        queryClient.clear();
        queryClient.setQueryData(["session-identity", auth.accessToken, auth.idToken], identity);
        navigate(resolvePostLoginPath(identity, returnTo), { replace: true });
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setExchangeError(localizeAuthError(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [code, localizeAuthError, navigate, queryClient, state, t, validationError]);

  const error = validationError ?? exchangeError;

  return (
    <AuthLayout>
      <AuthCard>
        <AuthHeading title={t("login.callback.signingIn")} />
        <div className="flex flex-col gap-4">
          {error ? (
            <>
              <Alert variant="destructive">
                <AlertTitle>{t("errors.auth.failedTitle")}</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
              <Link to="/login" className={`${buttonVariants({ size: "lg" })} w-full`}>
                {t("common.tryAgain")}
              </Link>
            </>
          ) : (
            <p
              role="status"
              className="flex items-center gap-3 border border-dashed border-border px-4 py-5 text-sm text-muted-foreground"
            >
              <Loader2Icon className="size-4 shrink-0 animate-spin" aria-hidden="true" />
              {t("login.callback.completing")}
            </p>
          )}
        </div>
      </AuthCard>
    </AuthLayout>
  );
}
