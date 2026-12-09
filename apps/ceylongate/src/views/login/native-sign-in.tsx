import { useEffect, useEffectEvent, useState, type FormEvent } from "react";
import { ExternalLink, Loader2Icon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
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
import { useI18n } from "@/lib/i18n/context";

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
  return err instanceof Error && /flow\s*id|sign-in session expired/i.test(err.message);
}

function retainNonConfidentialValues(
  authenticator: Authenticator | null,
  previousValues: Record<string, string>,
): Record<string, string> {
  if (!authenticator) return {};
  const retained: Record<string, string> = {};
  for (const param of sortedParams(authenticator)) {
    if (!isConfidential(param) && !/otp|token|code/i.test(param.param)) {
      const prev = previousValues[param.param];
      if (prev) retained[param.param] = prev;
    }
  }
  return retained;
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
  const { t, localizeAuthError, localizeAuthStepMessage } = useI18n();
  const [step, setStep] = useState<AuthStep | null>(null);
  const [selected, setSelected] = useState<Authenticator | null>(null);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  function labelFor(param: AuthParam): string {
    const key = param.param.toLowerCase();
    if (key === "username") {
      if (audience === "citizen") return t("login.field.nic");
      if (audience === "staff") return t("login.field.officer");
      if (audience === "partner") return t("login.field.partnerEmail");
      return t("login.native.paramUsername");
    }
    if (key === "password") return t("login.field.password");
    if (key === "token") return t("login.field.totp");
    if (key === "otpcode") return t("login.native.paramOtp");
    return param.displayName ?? param.param;
  }

  function apply(result: FlowResult) {
    if (result.status === "done") {
      onSignedIn(result.auth);
      return;
    }
    const nextAuth =
      result.step.stepType === "AUTHENTICATOR_PROMPT"
        ? (result.step.authenticators[0] ?? null)
        : null;
    setStep((previousStep) => {
      const isRetry =
        previousStep?.flowId === result.step.flowId &&
        nextAuth?.authenticatorId === selected?.authenticatorId;
      setValues((prevValues) => (isRetry ? retainNonConfidentialValues(nextAuth, prevValues) : {}));
      return result.step;
    });
    setSelected(nextAuth);
  }

  async function run(action: () => Promise<FlowResult>) {
    setBusy(true);
    setError(null);
    try {
      apply(await action());
    } catch (err) {
      setError(localizeAuthError(err));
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
      throw new Error(t("errors.auth.session_expired"));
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
          setError(localizeAuthError(err, "errors.auth.network_error"));
        }
      })
      .finally(() => !cancelled && setBusy(false));
    return () => {
      cancelled = true;
    };
  }, [audience, localizeAuthError]);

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

  const rawMessages =
    step?.messages.filter((message) => message.message || message.messageId) ?? [];
  const formattedMessages = rawMessages.reduce<{ key: string; type: string; text: string }[]>(
    (acc, message) => {
      const text = localizeAuthStepMessage(message);
      if (!acc.some((item) => item.text === text && item.type === message.type)) {
        acc.push({ key: message.messageId ?? message.message ?? text, type: message.type, text });
      }
      return acc;
    },
    [],
  );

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
                  onClick={restartFlow}
                  className="font-medium underline underline-offset-4"
                >
                  {t("common.tryAgain")}
                </button>
              </>
            )}
          </AlertDescription>
        </Alert>
      )}
      {formattedMessages.map((message) => (
        <Alert
          key={message.key}
          role={message.type === "ERROR" ? "alert" : "status"}
          variant={message.type === "ERROR" ? "destructive" : "default"}
        >
          <AlertDescription>{message.text}</AlertDescription>
        </Alert>
      ))}

      {busy && !step && (
        <p
          role="status"
          className="flex items-center gap-3 border border-dashed border-border px-4 py-5 text-sm text-muted-foreground"
        >
          <Loader2Icon className="size-4 shrink-0 animate-spin" aria-hidden="true" />
          {t("login.native.connecting")}
        </p>
      )}

      {step && step.stepType === "MULTI_OPTIONS_PROMPT" && !selected && (
        <FieldGroup className="gap-2">
          <FieldDescription>{t("login.native.chooseWay")}</FieldDescription>
          {step.authenticators.map((authenticator) => (
            <Button
              key={authenticator.authenticatorId}
              variant="outline"
              size="lg"
              disabled={busy}
              onClick={() => choose(authenticator)}
            >
              {authenticator.authenticator ?? authenticator.idp ?? t("common.continue")}
            </Button>
          ))}
        </FieldGroup>
      )}

      {step && selected && (
        <form onSubmit={submit}>
          <FieldGroup className="gap-5">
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
            <Field className="pt-1">
              <Button type="submit" size="lg" className="w-full" disabled={busy}>
                {busy && <Loader2Icon className="animate-spin" aria-hidden="true" />}
                {selected.authenticator && step.stepType === "MULTI_OPTIONS_PROMPT"
                  ? t("login.native.continueWith", { name: selected.authenticator })
                  : t("common.continue")}
              </Button>
              {(selected.authenticator === "TOTP" ||
                selected.requiredParams?.includes("token")) && (
                <FieldDescription>{t("login.native.totpHint")}</FieldDescription>
              )}
              {step.stepType === "MULTI_OPTIONS_PROMPT" && (
                <Button type="button" variant="ghost" onClick={() => setSelected(null)}>
                  {t("login.native.chooseAnother")}
                </Button>
              )}
            </Field>
          </FieldGroup>
        </form>
      )}

      <button
        type="button"
        className="inline-flex items-center gap-1.5 self-start text-left text-xs font-medium text-muted-foreground underline-offset-4 transition-colors hover:text-foreground hover:underline"
        onClick={() => {
          rememberReturnTo(destination);
          void startRedirectLogin(audience);
        }}
      >
        {t("login.native.useRedirect")}
        <ExternalLink className="size-3.5 shrink-0" aria-hidden="true" />
      </button>
    </div>
  );
}
