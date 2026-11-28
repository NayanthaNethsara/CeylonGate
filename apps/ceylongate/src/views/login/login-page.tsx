import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { ChoiceToggle } from "@/components/choice-toggle";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, Note, StepIndex } from "@/components/typography";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
  FieldLegend,
  FieldSet,
} from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import { clearStoredAuth, isWso2Configured, sanitizeReturnTo, signInDemo } from "@/lib/auth";
import { padIndex } from "@/lib/format";
import { useApplyPartner } from "@/lib/queries";
import { isConsentPath, resolvePostLoginPath, resolveSessionIdentity } from "@/lib/session";
import { NativeSignIn } from "@/views/login/native-sign-in";

type Audience = "citizen" | "staff" | "partner";

type LoginField = {
  id: string;
  label: string;
  defaultValue: string;
  type?: string;
  numeric?: boolean;
  autoComplete?: string;
  isIdentifier?: boolean;
};

const audiences: {
  value: Audience;
  label: string;
  sublabel: string;
  sublabelLang: string;
  destination: string;
  hint: string;
  fields: LoginField[];
}[] = [
  {
    value: "citizen",
    label: "Citizen",
    sublabel: "පුරවැසි",
    sublabelLang: "si",
    destination: "/citizen",
    hint: "No account needed. We send a code to the phone linked to your NIC.",
    fields: [
      { id: "nic", label: "NIC number", defaultValue: "903450342V", isIdentifier: true },
      {
        id: "sms",
        label: "6-digit code sent to your phone",
        defaultValue: "771 204",
        numeric: true,
        autoComplete: "one-time-code",
      },
    ],
  },
  {
    value: "staff",
    label: "Government staff",
    sublabel: "රාජ්‍ය නිලධාරී",
    sublabelLang: "si",
    destination: "/staff",
    hint: "Staff accounts are created by your department admin.",
    fields: [
      {
        id: "officer",
        label: "Official email or officer ID",
        defaultValue: "k.perera@wildlife.gov.lk",
        type: "email",
        autoComplete: "username",
        isIdentifier: true,
      },
      {
        id: "password",
        label: "Password",
        defaultValue: "password123",
        type: "password",
        autoComplete: "current-password",
      },
      {
        id: "totp",
        label: "6-digit code from your authenticator app",
        defaultValue: "482 910",
        numeric: true,
        autoComplete: "one-time-code",
      },
    ],
  },
  {
    value: "partner",
    label: "Partner business",
    sublabel: "Approved companies",
    sublabelLang: "en",
    destination: "/partner",
    hint: "Partner accounts are created when the government approves your business.",
    fields: [
      {
        id: "partner-email",
        label: "Work email",
        defaultValue: "s.demel@cinnamon.demo",
        type: "email",
        autoComplete: "username",
        isIdentifier: true,
      },
      {
        id: "partner-password",
        label: "Password",
        defaultValue: "password123",
        type: "password",
        autoComplete: "current-password",
      },
    ],
  },
];

const languages = [
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
  { value: "en", label: "English" },
];

const STAFF_DEMO_ACCOUNTS = [
  "k.perera@wildlife.gov.lk",
  "r.jayasinghe@immigration.gov.lk",
  "n.wickramasinghe@railway.gov.lk",
  "a.rajapaksha@ceylongate.gov.lk",
  "m.fernando@wildlife.gov.lk",
  "s.herath@immigration.gov.lk",
  "d.silva@ceylongate.gov.lk",
];

const PARTNER_DEMO_ACCOUNTS = ["s.demel@cinnamon.demo", "ops@hillcountry.demo"];

const APPLICATION_SCOPES = [
  "railways:read",
  "railways:book",
  "wildlife:read",
  "wildlife:book",
  "immigration:eta.submit",
  "wildlife:group.request",
];

const promises = [
  "Free for citizens",
  "Nothing shared without your consent",
  "Every action recorded",
];

export function LoginPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [audienceValue, setAudienceValue] = useState<Audience>("staff");
  const [language, setLanguage] = useState("en");
  const [searchParams] = useSearchParams();
  const audience = audiences.find((item) => item.value === audienceValue) ?? audiences[1];
  const destination = sanitizeReturnTo(searchParams.get("returnTo"), audience.destination);
  const identityServer = isWso2Configured();

  const [signInError, setSignInError] = useState<string | null>(null);
  const [signingIn, setSigningIn] = useState(false);

  const [showApply, setShowApply] = useState(false);
  const [partnerName, setPartnerName] = useState("");
  const [contact, setContact] = useState("");
  const [purpose, setPurpose] = useState("");
  const [agentCardUrl, setAgentCardUrl] = useState("");
  const [requestedScopes, setRequestedScopes] = useState<string[]>([
    "railways:read",
    "railways:book",
    "wildlife:read",
    "wildlife:book",
  ]);
  const applyPartner = useApplyPartner();

  async function handleSignedIn(token: string): Promise<void> {
    setSignInError(null);
    queryClient.clear();
    const safeReturnTo = sanitizeReturnTo(searchParams.get("returnTo"), "");
    if (isConsentPath(safeReturnTo)) {
      navigate(safeReturnTo, { replace: true });
      return;
    }
    const identity = await resolveSessionIdentity(token);
    if (identity.kind === "unassigned") {
      clearStoredAuth();
      setSignInError(
        "This account does not have a Citizen, Government Staff, or Partner role in CeylonGate.",
      );
      return;
    }
    queryClient.setQueryData(["session-identity", token], identity);
    navigate(resolvePostLoginPath(identity, safeReturnTo), { replace: true });
  }

  async function submitDemo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const identityInput = String(new FormData(event.currentTarget).get("identity") ?? "").trim();
    setSigningIn(true);
    setSignInError(null);
    try {
      const auth = await signInDemo(
        audience.value === "citizen" ? { nic: identityInput } : { email: identityInput },
      );
      await handleSignedIn(auth.accessToken);
    } catch (error) {
      setSignInError(error instanceof Error ? error.message : "Sign-in failed.");
    } finally {
      setSigningIn(false);
    }
  }

  function submitApplication(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (requestedScopes.length === 0) return;
    applyPartner.mutate({
      partner_name: partnerName.trim(),
      contact: contact.trim(),
      purpose: purpose.trim(),
      requested_scopes: requestedScopes,
      agent_card_url: agentCardUrl.trim() || undefined,
    });
  }

  const demoListId =
    audience.value === "staff"
      ? "staff-demo-accounts"
      : audience.value === "partner"
        ? "partner-demo-accounts"
        : undefined;
  const demoOptions = audience.value === "staff" ? STAFF_DEMO_ACCOUNTS : PARTNER_DEMO_ACCOUNTS;

  return (
    <PortalShell
      header={
        <GovHeader subtitle={<GovernmentLine />}>
          <ChoiceToggle
            label="Language"
            choices={languages}
            value={language}
            onChange={setLanguage}
          />
        </GovHeader>
      }
      footer={
        <>
          <span>{SANDBOX_NOTICE}</span>
          <span>Privacy notice · Personal Data Protection Act</span>
        </>
      }
    >
      <main className="mx-auto grid w-full max-w-7xl flex-1 items-center gap-10 px-4 py-10 sm:px-6 lg:grid-cols-[1fr_440px] lg:py-16">
        <section className="flex flex-col gap-10">
          <div className="flex max-w-xl flex-col gap-4">
            <Eyebrow>National service gateway</Eyebrow>
            <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
              Government services, used safely by people and their agents
            </h1>
            <p className="text-sm leading-relaxed">
              Citizens use services free in Sinhala, Tamil or English. Officers decide what needs a
              person. Approved businesses build on the same services, with your consent.
            </p>
          </div>
          <ol className="grid gap-3 sm:grid-cols-3">
            {promises.map((promise, index) => (
              <li key={promise} className="flex flex-col gap-1.5 border-t pt-3">
                <StepIndex>{padIndex(index)}</StepIndex>
                <span className="text-sm text-foreground">{promise}</span>
              </li>
            ))}
          </ol>

          {showApply && (
            <Card id="apply" className="max-w-xl">
              <CardHeader>
                <CardTitle className="text-base">Apply to become a CeylonGate partner</CardTitle>
                <CardDescription>
                  A platform admin reviews your application and sets your scopes and rate limit.
                </CardDescription>
              </CardHeader>
              <form onSubmit={submitApplication} className="contents">
                <CardContent>
                  <FieldGroup>
                    {applyPartner.error && (
                      <Alert variant="destructive">
                        <AlertDescription>{applyPartner.error.message}</AlertDescription>
                      </Alert>
                    )}
                    {applyPartner.data && (
                      <Alert role="status">
                        <AlertTitle>Application submitted</AlertTitle>
                        <AlertDescription>
                          Reference {applyPartner.data.id} · status: {applyPartner.data.status}.
                        </AlertDescription>
                      </Alert>
                    )}
                    <Field>
                      <FieldLabel htmlFor="apply-name">Business name</FieldLabel>
                      <Input
                        id="apply-name"
                        name="partner_name"
                        required
                        minLength={2}
                        value={partnerName}
                        onChange={(event) => setPartnerName(event.target.value)}
                        placeholder="e.g. Serendib Voyages"
                      />
                    </Field>
                    <Field>
                      <FieldLabel htmlFor="apply-contact">Contact email</FieldLabel>
                      <Input
                        id="apply-contact"
                        name="contact"
                        type="email"
                        required
                        autoCorrect="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        value={contact}
                        onChange={(event) => setContact(event.target.value)}
                        placeholder="ops@company.lk"
                      />
                    </Field>
                    <Field>
                      <FieldLabel htmlFor="apply-purpose">How you will use CeylonGate</FieldLabel>
                      <Textarea
                        id="apply-purpose"
                        name="purpose"
                        required
                        rows={2}
                        value={purpose}
                        onChange={(event) => setPurpose(event.target.value)}
                        placeholder="Booking rail and safari permits for guests"
                      />
                    </Field>
                    <Field>
                      <FieldLabel htmlFor="apply-card">Agent card URL (optional)</FieldLabel>
                      <Input
                        id="apply-card"
                        name="agent_card_url"
                        type="url"
                        autoCorrect="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        value={agentCardUrl}
                        onChange={(event) => setAgentCardUrl(event.target.value)}
                        placeholder="https://agent.company.lk/.well-known/agent-card.json"
                      />
                    </Field>
                    <FieldSet>
                      <FieldLegend variant="label">Requested scopes</FieldLegend>
                      <div className="grid gap-2 sm:grid-cols-2">
                        {APPLICATION_SCOPES.map((scope) => (
                          <Field key={scope} orientation="horizontal">
                            <Checkbox
                              id={`apply-${scope}`}
                              checked={requestedScopes.includes(scope)}
                              onCheckedChange={(checked) =>
                                setRequestedScopes(
                                  checked
                                    ? [...requestedScopes, scope]
                                    : requestedScopes.filter((item) => item !== scope),
                                )
                              }
                            />
                            <FieldLabel htmlFor={`apply-${scope}`} className="font-normal">
                              {scope}
                            </FieldLabel>
                          </Field>
                        ))}
                      </div>
                    </FieldSet>
                  </FieldGroup>
                </CardContent>
                <CardFooter className="gap-2">
                  <Button
                    type="submit"
                    disabled={applyPartner.isPending || requestedScopes.length === 0}
                  >
                    {applyPartner.isPending ? "Submitting…" : "Submit application"}
                  </Button>
                  <Button type="button" variant="outline" onClick={() => setShowApply(false)}>
                    Close
                  </Button>
                </CardFooter>
              </form>
            </Card>
          )}
        </section>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Sign in</CardTitle>
            <CardDescription>Choose who you are.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-5">
            <Tabs
              value={audienceValue}
              onValueChange={(value) => setAudienceValue(value as Audience)}
            >
              <TabsList variant="line" className="h-auto w-full">
                {audiences.map((item) => (
                  <TabsTrigger
                    key={item.value}
                    value={item.value}
                    className="h-auto flex-col items-start py-1.5"
                  >
                    <span>{item.label}</span>
                    <span
                      lang={item.sublabelLang}
                      className="text-[10px] font-normal text-muted-foreground"
                    >
                      {item.sublabel}
                    </span>
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>

            {signInError && (
              <Alert variant="destructive">
                <AlertDescription>{signInError}</AlertDescription>
              </Alert>
            )}
            {identityServer ? (
              <NativeSignIn
                destination={destination}
                onSignedIn={(auth) => {
                  void handleSignedIn(auth.accessToken).catch((error: unknown) => {
                    setSignInError(
                      error instanceof Error ? error.message : "Could not load your account role.",
                    );
                  });
                }}
              />
            ) : (
              <form onSubmit={(event) => void submitDemo(event)}>
                <FieldGroup>
                  {demoListId && (
                    <datalist id={demoListId}>
                      {demoOptions.map((account) => (
                        <option key={account} value={account} />
                      ))}
                    </datalist>
                  )}
                  {audience.fields.map((field, index) => (
                    <Field key={`${audience.value}-${field.id}`}>
                      <FieldLabel htmlFor={field.id}>{field.label}</FieldLabel>
                      <Input
                        id={field.id}
                        name={index === 0 ? "identity" : field.id}
                        list={index === 0 ? demoListId : undefined}
                        type={field.type ?? "text"}
                        inputMode={field.numeric ? "numeric" : undefined}
                        autoComplete={field.autoComplete}
                        autoCorrect={field.isIdentifier ? "off" : undefined}
                        autoCapitalize={field.isIdentifier ? "none" : undefined}
                        spellCheck={field.isIdentifier ? false : undefined}
                        required={index === 0}
                        defaultValue={field.defaultValue}
                        className={field.numeric ? "tracking-widest" : undefined}
                      />
                    </Field>
                  ))}
                  <Field>
                    <Button type="submit" size="lg" disabled={signingIn}>
                      {signingIn ? "Signing in…" : "Sign in"}
                    </Button>
                    <FieldDescription className="flex flex-wrap justify-between gap-2">
                      <a href="#forgot">Forgot password</a>
                      <span>{audience.hint}</span>
                    </FieldDescription>
                    <FieldDescription>
                      Demo mode: the identity server is not configured. Seeded accounts sign in with
                      any password; pick one from the list.
                    </FieldDescription>
                  </Field>
                </FieldGroup>
              </form>
            )}
          </CardContent>
          <CardFooter className="flex-col items-start gap-2 border-t">
            <Eyebrow>Other ways in</Eyebrow>
            <p className="text-xs leading-relaxed">
              <strong className="text-foreground">Citizens</strong> sign in with NIC number and a
              code sent to their phone, or ask questions without signing in.
            </p>
            <p className="text-xs leading-relaxed">
              <strong className="text-foreground">Businesses</strong> sign in to the partner portal,
              or{" "}
              <button
                type="button"
                onClick={() => setShowApply(true)}
                className="text-primary underline-offset-4 hover:underline"
              >
                apply to become a partner
              </button>
              .
            </p>
            <Note>
              Sign-in is handled by the government identity server. Demo uses seeded profiles.
            </Note>
          </CardFooter>
        </Card>
      </main>
    </PortalShell>
  );
}
