import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { Loader2Icon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { consumeReturnTo, exchangeCodeForToken } from "@/lib/auth";
import { formatAuthError } from "@/lib/errors";

export function CallbackPage() {
  const navigate = useNavigate();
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
    exchangeCodeForToken(code, state)
      .then(() => {
        if (!cancelled) {
          navigate(consumeReturnTo("/"), { replace: true });
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setExchangeError(formatAuthError(err));
        }
      });
    return () => {
      cancelled = true;
    };
  }, [code, navigate, state, validationError]);

  const error = validationError ?? exchangeError;

  return (
    <main className="flex min-h-dvh items-center justify-center p-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>Cinnamon Life Concierge</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          {error ? (
            <>
              <Alert variant="destructive">
                <AlertTitle>Sign-in failed</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
              <Link to="/" className={buttonVariants()}>
                Back to the concierge
              </Link>
            </>
          ) : (
            <p className="flex items-center gap-2 text-muted-foreground">
              <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
              Completing government sign-in…
            </p>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
