import { useEffect, useState, type FormEvent } from "react";
import { ExternalLinkIcon, Loader2Icon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  rememberReturnTo,
  startNativeLogin,
  startOAuthLogin,
  submitAuthenticator,
  type AuthParam,
  type AuthStep,
  type Authenticator,
  type FlowResult,
  type StoredAuth,
} from "@/lib/auth";
import { formatAuthError } from "@/lib/errors";

function isConfidential(param: AuthParam): boolean {
  return Boolean(param.confidential ?? param.isConfidential);
}

function sortedParams(authenticator: Authenticator): AuthParam[] {
  return [...(authenticator.metadata?.params ?? [])].sort((a, b) => a.order - b.order);
}

function needsInput(authenticator: Authenticator): boolean {
  return (
    authenticator.metadata?.promptType === "USER_PROMPT" && sortedParams(authenticator).length > 0
  );
}

function labelFor(param: AuthParam): string {
  const key = param.param.toLowerCase();
  if (key === "username") return "Email";
  if (key === "password") return "Password";
  if (key === "token") return "Authenticator code";
  if (key === "otpcode") return "One-time code";
  return param.displayName ?? param.param;
}

function isFlowExpired(err: unknown): boolean {
  return err instanceof Error && /flow\s*id|session expired/i.test(err.message);
}

/**
 * Sign-in on Cinnamon's own page: Asgardeo's authentication API drives this form, step by
 * step (password, then an authenticator code if the account has one). The hosted page is a
 * link away for anything this form cannot show.
 */
export function NativeSignIn({
  destination,
  onSignedIn,
}: {
  destination: string;
  onSignedIn: (auth: StoredAuth) => void;
}) {
  const [step, setStep] = useState<AuthStep | null>(null);
  const [selected, setSelected] = useState<Authenticator | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function apply(result: FlowResult) {
    if (result.status === "done") {
      onSignedIn(result.auth);
      return;
    }
    setStep(result.step);
    setValues({});
    setSelected(
      result.step.stepType === "AUTHENTICATOR_PROMPT"
        ? (result.step.authenticators[0] ?? null)
        : null,
    );
  }

  async function run(action: () => Promise<FlowResult>) {
    setBusy(true);
    setError(null);
    try {
      apply(await action());
    } catch (err) {
      setError(formatAuthError(err, "Sign-in failed. Please try again."));
    } finally {
      setBusy(false);
    }
  }

  async function submitWithRecovery(
    current: AuthStep,
    authenticatorId: string,
    submitted?: Record<string, string>,
  ): Promise<FlowResult> {
    try {
      return await submitAuthenticator(current, authenticatorId, submitted);
    } catch (err) {
      if (!isFlowExpired(err)) throw err;
      // The flow timed out while the guest typed: start a fresh one and send the same answer.
      const fresh = await startNativeLogin();
      if (fresh.status === "done") return fresh;
      if (fresh.step.authenticators.some((item) => item.authenticatorId === authenticatorId)) {
        return submitAuthenticator(fresh.step, authenticatorId, submitted);
      }
      return fresh;
    }
  }

  useEffect(() => {
    let cancelled = false;
    startNativeLogin()
      .then((result) => {
        if (cancelled) return;
        if (result.status === "done") {
          onSignedIn(result.auth);
          return;
        }
        setStep(result.step);
        setSelected(
          result.step.stepType === "AUTHENTICATOR_PROMPT"
            ? (result.step.authenticators[0] ?? null)
            : null,
        );
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(formatAuthError(err, "Could not reach the identity server."));
      })
      .finally(() => !cancelled && setBusy(false));
    return () => {
      cancelled = true;
    };
    // Start once per mount; onSignedIn is stable for the page's life.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function hosted() {
    rememberReturnTo(destination);
    void startOAuthLogin(destination);
  }

  function choose(authenticator: Authenticator) {
    if (!step) return;
    if (authenticator.metadata?.promptType === "REDIRECTION_PROMPT") {
      hosted();
      return;
    }
    if (needsInput(authenticator)) {
      setSelected(authenticator);
      setValues({});
      return;
    }
    void run(() => submitWithRecovery(step, authenticator.authenticatorId));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!step || !selected) return;
    void run(() => submitWithRecovery(step, selected.authenticatorId, values));
  }

  const messages = (step?.messages ?? []).filter((message) => message.message);

  return (
    <div className="flex flex-col gap-4">
      {error && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>
            {error}
            {!step && (
              <>
                {" "}
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void run(() => startNativeLogin())}
                  className="font-medium underline underline-offset-4"
                >
                  Try again
                </button>
              </>
            )}
          </AlertDescription>
        </Alert>
      )}
      {messages.map((message) => (
        <Alert key={message.messageId ?? message.message} role="status">
          <AlertDescription>{message.message}</AlertDescription>
        </Alert>
      ))}

      {busy && !step && (
        <p
          role="status"
          className="flex items-center gap-3 rounded-2xl border border-dashed border-border px-4 py-5 text-sm text-muted-foreground"
        >
          <Loader2Icon className="size-4 shrink-0 animate-spin" aria-hidden="true" />
          Connecting to Asgardeo…
        </p>
      )}

      {step && step.stepType === "MULTI_OPTIONS_PROMPT" && !selected && (
        <div className="flex flex-col gap-2">
          <p className="text-sm text-muted-foreground">Choose how to sign in</p>
          {step.authenticators.map((authenticator) => (
            <Button
              key={authenticator.authenticatorId}
              variant="outline"
              size="lg"
              disabled={busy}
              onClick={() => choose(authenticator)}
            >
              {authenticator.authenticator ?? authenticator.idp ?? "Continue"}
            </Button>
          ))}
        </div>
      )}

      {step && selected && (
        <form onSubmit={submit} className="flex flex-col gap-4">
          {sortedParams(selected).map((param, index) => (
            <label
              key={`${selected.authenticatorId}-${param.param}`}
              className="flex flex-col gap-1.5 text-sm font-medium"
            >
              {labelFor(param)}
              <input
                type={
                  isConfidential(param) ? "password" : param.param === "username" ? "email" : "text"
                }
                autoComplete={
                  param.param === "username"
                    ? "username"
                    : param.param === "password"
                      ? "current-password"
                      : "one-time-code"
                }
                autoFocus={index === 0}
                required
                value={values[param.param] ?? ""}
                onChange={(event) => setValues({ ...values, [param.param]: event.target.value })}
                className="h-12 rounded-xl border border-input bg-background px-4 text-[15px] font-normal outline-none transition-[box-shadow,border-color] focus-visible:border-brand focus-visible:ring-4 focus-visible:ring-brand/15"
              />
            </label>
          ))}
          <Button type="submit" size="lg" className="h-12 w-full rounded-xl" disabled={busy}>
            {busy && <Loader2Icon className="animate-spin" aria-hidden="true" />}
            {selected.authenticator && step.stepType === "MULTI_OPTIONS_PROMPT"
              ? `Continue with ${selected.authenticator}`
              : "Sign in"}
          </Button>
          {step.stepType === "MULTI_OPTIONS_PROMPT" && (
            <Button type="button" variant="ghost" onClick={() => setSelected(null)}>
              Choose another way
            </Button>
          )}
        </form>
      )}

      <button
        type="button"
        onClick={hosted}
        className="inline-flex items-center gap-1.5 self-start text-xs font-medium text-muted-foreground underline-offset-4 transition-colors hover:text-foreground hover:underline"
      >
        Use the Asgardeo sign-in page instead
        <ExternalLinkIcon className="size-3.5 shrink-0" aria-hidden="true" />
      </button>
    </div>
  );
}
