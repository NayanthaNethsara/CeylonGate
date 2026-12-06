import { useEffect, useEffectEvent, useState, type FormEvent } from "react";
import { Loader2Icon } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  rememberReturnTo,
  startNativeLogin,
  startRedirectLogin,
  submitAuthenticator,
  type AuthParam,
  type AuthStep,
  type Authenticator,
  type FlowResult,
  type LoginAudience,
  type StoredAuth,
} from "@/lib/auth";

const paramLabels: Record<string, string> = {
  username: "Username, NIC number or official email",
  password: "Password",
  token: "6-digit code from your authenticator app",
  otpcode: "Code sent to your phone or email",
};

function labelFor(param: AuthParam): string {
  return paramLabels[param.param.toLowerCase()] ?? param.displayName ?? param.param;
}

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

function isFlowIdError(err: unknown): boolean {
  return err instanceof Error && /flow\s*id/i.test(err.message);
}

export function NativeSignIn({
  audience,
  destination,
  onSignedIn,
}: {
  audience: LoginAudience;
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
    const options = result.step.authenticators;
    setSelected(result.step.stepType === "AUTHENTICATOR_PROMPT" ? (options[0] ?? null) : null);
  }

  async function run(action: () => Promise<FlowResult>) {
    setBusy(true);
    setError(null);
    try {
      apply(await action());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  async function submitWithFlowRecovery(
    currentStep: AuthStep,
    authenticatorId: string,
    submittedValues?: Record<string, string>,
  ): Promise<FlowResult> {
    try {
      return await submitAuthenticator(currentStep, authenticatorId, submittedValues);
    } catch (err) {
      if (!isFlowIdError(err)) {
        throw err;
      }
      const fresh = await startNativeLogin(audience);
      if (fresh.status === "done") {
        return fresh;
      }
      const matching = fresh.step.authenticators.some(
        (item) => item.authenticatorId === authenticatorId,
      );
      if (matching) {
        return submitAuthenticator(fresh.step, authenticatorId, submittedValues);
      }
      apply(fresh);
      throw new Error("Your sign-in session refreshed. Please continue.");
    }
  }

  function restartFlow() {
    setStep(null);
    setSelected(null);
    setValues({});
    void run(() => startNativeLogin(audience));
  }

  const applyInitialStep = useEffectEvent(apply);

  useEffect(() => {
    let cancelled = false;
    startNativeLogin(audience)
      .then((result) => !cancelled && applyInitialStep(result))
      .catch((err: unknown) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Could not reach the identity server.");
        }
      })
      .finally(() => !cancelled && setBusy(false));
    return () => {
      cancelled = true;
    };
  }, [audience]);

  function choose(authenticator: Authenticator) {
    if (!step) return;
    if (authenticator.metadata?.promptType === "REDIRECTION_PROMPT") {
      rememberReturnTo(destination);
      void startRedirectLogin(audience);
      return;
    }
    if (needsInput(authenticator)) {
      setSelected(authenticator);
      setValues({});
      return;
    }
    void run(() => submitWithFlowRecovery(step, authenticator.authenticatorId));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!step || !selected) return;
    void run(() => submitWithFlowRecovery(step, selected.authenticatorId, values));
  }

  const messages = step?.messages.filter((message) => message.message) ?? [];

  return (
    <div className="flex flex-col gap-3">
      {error && (
        <Alert variant="destructive">
          <AlertTitle>Sign-in problem</AlertTitle>
          <AlertDescription className="flex flex-col gap-2">
            <span>{error}</span>
            {/app[- ]native/i.test(error) && (
              <span>
                If app-native sign-in is not enabled for this application, use the identity server
                page instead.
              </span>
            )}
            <Button
              type="button"
              variant="outline"
              size="sm"
              className="self-start"
              disabled={busy}
              onClick={restartFlow}
            >
              Restart sign-in
            </Button>
          </AlertDescription>
        </Alert>
      )}
      {messages.map((message) => (
        <Alert
          key={message.messageId ?? message.message}
          variant={message.type === "ERROR" ? "destructive" : "default"}
        >
          <AlertDescription>{message.message}</AlertDescription>
        </Alert>
      ))}

      {busy && !step && (
        <p className="flex items-center gap-2 text-muted-foreground">
          <Loader2Icon className="size-4 animate-spin" aria-hidden="true" />
          Connecting to the government identity server…
        </p>
      )}

      {step && step.stepType === "MULTI_OPTIONS_PROMPT" && !selected && (
        <FieldGroup className="gap-2">
          <FieldDescription>Choose how to continue</FieldDescription>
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
        </FieldGroup>
      )}

      {step && selected && (
        <form onSubmit={submit}>
          <FieldGroup className="gap-3.5">
            {sortedParams(selected).map((param, index) => (
              <Field key={`${selected.authenticatorId}-${param.param}`}>
                <FieldLabel htmlFor={`auth-${param.param}`}>{labelFor(param)}</FieldLabel>
                <Input
                  id={`auth-${param.param}`}
                  type={isConfidential(param) ? "password" : "text"}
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
                />
              </Field>
            ))}
            <Field>
              <Button type="submit" size="lg" disabled={busy}>
                {busy && <Loader2Icon className="animate-spin" aria-hidden="true" />}
                {selected.authenticator && step.stepType === "MULTI_OPTIONS_PROMPT"
                  ? `Continue with ${selected.authenticator}`
                  : "Continue"}
              </Button>
              {(selected.authenticator === "TOTP" ||
                selected.requiredParams?.includes("token")) && (
                <FieldDescription>
                  Enter the 6-digit code from your authenticator app. First-time enrollment can be
                  set up on the identity server sign-in page below.
                </FieldDescription>
              )}
              {step.stepType === "MULTI_OPTIONS_PROMPT" && (
                <Button type="button" variant="ghost" onClick={() => setSelected(null)}>
                  Choose another way
                </Button>
              )}
            </Field>
          </FieldGroup>
        </form>
      )}

      <Button
        type="button"
        variant="link"
        className="self-start"
        onClick={() => {
          rememberReturnTo(destination);
          void startRedirectLogin(audience);
        }}
      >
        Use the identity server sign-in page instead
      </Button>
    </div>
  );
}
