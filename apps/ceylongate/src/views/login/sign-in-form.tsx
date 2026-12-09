import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { Building, Landmark, Loader2Icon, UserRound, type LucideIcon } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Field, FieldDescription, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  clearStoredAuth,
  clientIdForAudience,
  isWso2Configured,
  sanitizeReturnTo,
  signInDemo,
} from "@/lib/auth";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { isConsentPath, resolvePostLoginPath, resolveSessionIdentity } from "@/lib/session";
import { NativeSignIn } from "@/views/login/native-sign-in";

export type Audience = "citizen" | "staff" | "partner";

type LoginField = {
  id: string;
  labelKey: TranslationKey;
  defaultValue: string;
  type?: string;
  numeric?: boolean;
  autoComplete?: string;
  isIdentifier?: boolean;
};

type AudienceConfig = {
  labelKey: TranslationKey;
  icon: LucideIcon;
  destination: string;
  hintKey: TranslationKey;
  fields: LoginField[];
  demoAccounts: { label: string; value: string }[];
};

const AUDIENCES: Record<Audience, AudienceConfig> = {
  citizen: {
    labelKey: "login.audience.citizen",
    icon: UserRound,
    destination: "/citizen/services",
    hintKey: "login.hint.citizen",
    fields: [
      { id: "nic", labelKey: "login.field.nic", defaultValue: "903450342V", isIdentifier: true },
      {
        id: "sms",
        labelKey: "login.field.sms",
        defaultValue: "771 204",
        numeric: true,
        autoComplete: "one-time-code",
      },
    ],
    demoAccounts: [{ label: "Nimal Perera", value: "903450342V" }],
  },
  staff: {
    labelKey: "login.audience.staff",
    icon: Landmark,
    destination: "/staff",
    hintKey: "login.hint.staff",
    fields: [
      {
        id: "officer",
        labelKey: "login.field.officer",
        defaultValue: "k.perera@wildlife.gov.lk",
        type: "email",
        autoComplete: "username",
        isIdentifier: true,
      },
      {
        id: "password",
        labelKey: "login.field.password",
        defaultValue: "password123",
        type: "password",
        autoComplete: "current-password",
      },
      {
        id: "totp",
        labelKey: "login.field.totp",
        defaultValue: "482 910",
        numeric: true,
        autoComplete: "one-time-code",
      },
    ],
    demoAccounts: [
      { label: "Wildlife warden", value: "k.perera@wildlife.gov.lk" },
      { label: "Immigration", value: "r.jayasinghe@immigration.gov.lk" },
      { label: "Railways", value: "n.wickramasinghe@railway.gov.lk" },
      { label: "Platform admin", value: "a.rajapaksha@ceylongate.gov.lk" },
      { label: "Dept admin", value: "m.fernando@wildlife.gov.lk" },
      { label: "Auditor", value: "d.silva@ceylongate.gov.lk" },
    ],
  },
  partner: {
    labelKey: "login.audience.partner",
    icon: Building,
    destination: "/partner",
    hintKey: "login.hint.partner",
    fields: [
      {
        id: "partner-email",
        labelKey: "login.field.partnerEmail",
        defaultValue: "s.demel@cinnamon.demo",
        type: "email",
        autoComplete: "username",
        isIdentifier: true,
      },
      {
        id: "partner-password",
        labelKey: "login.field.password",
        defaultValue: "password123",
        type: "password",
        autoComplete: "current-password",
      },
    ],
    demoAccounts: [
      { label: "Cinnamon Life", value: "s.demel@cinnamon.demo" },
      { label: "Hill Country Tours", value: "ops@hillcountry.demo" },
    ],
  },
};

/**
 * Sign-in form with an audience switcher. The page column is top-aligned, so a
 * shorter or taller form for another audience only moves what sits below it.
 */
export function SignInForm({ audiences }: { audiences: Audience[] }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { t, localizeAuthError } = useI18n();
  const [searchParams] = useSearchParams();
  const requested = searchParams.get("as") as Audience | null;
  const [audienceValue, setAudienceValue] = useState<Audience>(
    requested && audiences.includes(requested) ? requested : audiences[0],
  );
  const destination = sanitizeReturnTo(
    searchParams.get("returnTo"),
    AUDIENCES[audienceValue].destination,
  );
  const identityServer = isWso2Configured();
  const [signInError, setSignInError] = useState<string | null>(null);

  async function handleSignedIn(token: string, idToken?: string | null): Promise<void> {
    setSignInError(null);
    queryClient.clear();
    const safeReturnTo = sanitizeReturnTo(searchParams.get("returnTo"), "");
    if (isConsentPath(safeReturnTo)) {
      navigate(safeReturnTo, { replace: true });
      return;
    }
    const identity = await resolveSessionIdentity(token, idToken);
    if (identity.kind === "unassigned") {
      clearStoredAuth();
      setSignInError(t("errors.auth.unassigned"));
      return;
    }
    queryClient.setQueryData(["session-identity", token, idToken ?? null], identity);
    navigate(resolvePostLoginPath(identity, safeReturnTo), { replace: true });
  }

  return (
    <div className="flex flex-col gap-6 [@media(max-height:900px)]:gap-5">
      {audiences.length > 1 && (
        <Tabs
          value={audienceValue}
          onValueChange={(value) => {
            setAudienceValue(value as Audience);
            setSignInError(null);
          }}
        >
          <TabsList
            aria-label={t("login.cardDescription")}
            className="grid h-11 w-full"
            style={{ gridTemplateColumns: `repeat(${audiences.length}, minmax(0, 1fr))` }}
          >
            {audiences.map((value) => {
              const Icon = AUDIENCES[value].icon;
              return (
                <TabsTrigger
                  key={value}
                  value={value}
                  className="h-full gap-1.5 px-2 text-[13px] font-medium tracking-normal normal-case data-active:shadow-xs"
                >
                  <Icon aria-hidden="true" />
                  {t(AUDIENCES[value].labelKey)}
                </TabsTrigger>
              );
            })}
          </TabsList>
        </Tabs>
      )}

      {signInError && (
        <Alert variant="destructive" role="alert">
          <AlertDescription>{signInError}</AlertDescription>
        </Alert>
      )}

      {identityServer ? (
        <NativeSignIn
          key={`${audienceValue}-${clientIdForAudience(audienceValue)}`}
          audience={audienceValue}
          destination={destination}
          onSignedIn={(auth) => {
            void handleSignedIn(auth.accessToken, auth.idToken).catch((error: unknown) => {
              clearStoredAuth();
              setSignInError(localizeAuthError(error, "errors.auth.roleLoadFailed"));
            });
          }}
        />
      ) : null}
      {identityServer && (
        <p className="text-xs leading-relaxed text-muted-foreground">
          {t(AUDIENCES[audienceValue].hintKey)}
        </p>
      )}
      {identityServer ? null : (
        <DemoForm
          key={audienceValue}
          audience={audienceValue}
          onError={setSignInError}
          onSignedIn={(token) => handleSignedIn(token)}
        />
      )}
    </div>
  );
}

function DemoForm({
  audience,
  onError,
  onSignedIn,
}: {
  audience: Audience;
  onError: (message: string | null) => void;
  onSignedIn: (token: string) => Promise<void>;
}) {
  const { t, localizeAuthError } = useI18n();
  const config = AUDIENCES[audience];
  const [identity, setIdentity] = useState(config.fields[0].defaultValue);
  const [signingIn, setSigningIn] = useState(false);
  const demoListId = audience === "citizen" ? undefined : `${audience}-demo-accounts`;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = identity.trim();
    setSigningIn(true);
    onError(null);
    try {
      const auth = await signInDemo(audience === "citizen" ? { nic: value } : { email: value });
      await onSignedIn(auth.accessToken);
    } catch (error) {
      onError(localizeAuthError(error));
    } finally {
      setSigningIn(false);
    }
  }

  return (
    <form onSubmit={(event) => void submit(event)}>
      <FieldGroup className="gap-5">
        {demoListId && (
          <datalist id={demoListId}>
            {config.demoAccounts.map((account) => (
              <option key={account.value} value={account.value} />
            ))}
          </datalist>
        )}
        {config.fields.map((field, index) => (
          <Field key={field.id}>
            <FieldLabel htmlFor={field.id}>{t(field.labelKey)}</FieldLabel>
            {index === 0 ? (
              <Input
                id={field.id}
                name="identity"
                list={demoListId}
                type={field.type ?? "text"}
                autoComplete={field.autoComplete}
                autoCorrect={field.isIdentifier ? "off" : undefined}
                autoCapitalize={field.isIdentifier ? "none" : undefined}
                spellCheck={field.isIdentifier ? false : undefined}
                required
                value={identity}
                onChange={(event) => setIdentity(event.target.value)}
              />
            ) : (
              <Input
                id={field.id}
                name={field.id}
                type={field.type ?? "text"}
                inputMode={field.numeric ? "numeric" : undefined}
                autoComplete={field.autoComplete}
                defaultValue={field.defaultValue}
                className={field.numeric ? "font-mono tracking-widest" : undefined}
              />
            )}
            {index === 0 && config.demoAccounts.length > 1 && (
              <div className="flex flex-col gap-2 pt-1">
                <span className="text-xs text-muted-foreground">{t("login.demoProfiles")}</span>
                <div className="flex flex-wrap gap-1.5">
                  {config.demoAccounts.map((account) => {
                    const active = identity === account.value;
                    return (
                      <Button
                        key={account.value}
                        type="button"
                        size="xs"
                        variant="outline"
                        aria-pressed={active}
                        onClick={() => setIdentity(account.value)}
                        className="font-medium tracking-normal normal-case aria-pressed:border-foreground aria-pressed:bg-foreground aria-pressed:text-background aria-pressed:hover:bg-foreground/90"
                      >
                        {account.label}
                      </Button>
                    );
                  })}
                </div>
              </div>
            )}
          </Field>
        ))}
        <Field className="pt-1">
          <Button type="submit" size="lg" className="w-full" disabled={signingIn}>
            {signingIn && <Loader2Icon className="animate-spin" aria-hidden="true" />}
            {signingIn ? t("login.submitting") : t("login.submit")}
          </Button>
          <FieldDescription className="text-xs">{t(config.hintKey)}</FieldDescription>
        </Field>
      </FieldGroup>
    </form>
  );
}
