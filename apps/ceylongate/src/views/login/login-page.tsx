import { useState, type FormEvent } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { GovernmentLine } from "@/components/brand";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { Eyebrow, StepIndex } from "@/components/typography";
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
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Textarea } from "@/components/ui/textarea";
import {
  clearStoredAuth,
  clientIdForAudience,
  isWso2Configured,
  sanitizeReturnTo,
  signInDemo,
} from "@/lib/auth";
import { formatAuthError } from "@/lib/errors";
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
    label: "Staff",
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
    label: "Partner",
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

const DEMO_QUICK_ACCOUNTS: Record<Audience, { label: string; value: string }[]> = {
  citizen: [{ label: "Nimal Perera", value: "903450342V" }],
  staff: [
    { label: "Wildlife warden", value: "k.perera@wildlife.gov.lk" },
    { label: "Immigration", value: "r.jayasinghe@immigration.gov.lk" },
    { label: "Railways", value: "n.wickramasinghe@railway.gov.lk" },
    { label: "Platform admin", value: "a.rajapaksha@ceylongate.gov.lk" },
    { label: "Dept admin", value: "m.fernando@wildlife.gov.lk" },
    { label: "Auditor", value: "d.silva@ceylongate.gov.lk" },
  ],
  partner: [
    { label: "Cinnamon Life", value: "s.demel@cinnamon.demo" },
    { label: "Hill Country Tours", value: "ops@hillcountry.demo" },
  ],
};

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
  const [searchParams] = useSearchParams();
  const audience = audiences.find((item) => item.value === audienceValue) ?? audiences[1];
  const destination = sanitizeReturnTo(searchParams.get("returnTo"), audience.destination);
  const identityServer = isWso2Configured();

  const [identityOverrides, setIdentityOverrides] = useState<Partial<Record<Audience, string>>>({});
  const activeIdentity = identityOverrides[audience.value] ?? audience.fields[0].defaultValue;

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
      setSignInError(
        "This account does not have a Citizen, Government Staff, or Partner role in CeylonGate.",
      );
      return;
    }
    queryClient.setQueryData(["session-identity", token, idToken ?? null], identity);
    navigate(resolvePostLoginPath(identity, safeReturnTo), { replace: true });
  }

  async function submitDemo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const identityInput = activeIdentity.trim();
    setSigningIn(true);
    setSignInError(null);
    try {
      const auth = await signInDemo(
        audience.value === "citizen" ? { nic: identityInput } : { email: identityInput },
      );
      await handleSignedIn(auth.accessToken);
    } catch (error) {
      setSignInError(formatAuthError(error));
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
  const quickAccounts = DEMO_QUICK_ACCOUNTS[audience.value];

  return (
    <PortalShell
      header={<GovHeader subtitle={<GovernmentLine />} />}
      footer={
        <>
          <span>{SANDBOX_NOTICE}</span>
          <span>Privacy notice · Personal Data Protection Act</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto grid w-full max-w-screen-2xl flex-1 items-center gap-8 px-4 py-4 sm:px-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(400px,460px)] lg:gap-12 lg:px-10 lg:py-6"
      >
        <section className="flex flex-col gap-6">
          <div className="flex max-w-xl flex-col gap-3">
            <Eyebrow>National service gateway</Eyebrow>
            <h1 className="text-[clamp(1.75rem,1.25rem+1.6vw,2.65rem)] leading-[1.12] font-semibold tracking-[-0.025em]">
              Government services, used safely by people and their agents
            </h1>
            <p className="text-[15px] leading-relaxed text-muted-foreground">
              Citizens use services free in Sinhala, Tamil or English. Officers decide what needs a
              person. Approved businesses build on the same services, with your consent.
            </p>
          </div>
          <ol className="grid max-w-2xl gap-4 sm:grid-cols-3">
            {promises.map((promise, index) => (
              <li key={promise} className="flex flex-col gap-2">
                <div className="flex items-center gap-2">
                  <StepIndex className="self-start">{padIndex(index)}</StepIndex>
                  <span
                    aria-hidden="true"
                    className="h-px flex-1 bg-gradient-to-r from-identity-accent/40 to-transparent"
                  />
                </div>
                <span className="text-[13px] font-medium text-foreground">{promise}</span>
              </li>
            ))}
          </ol>
        </section>

        <Card size="sm" className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">Sign in</CardTitle>
            <CardDescription>Choose who you are.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Tabs
              value={audienceValue}
              onValueChange={(value) => {
                setAudienceValue(value as Audience);
                setSignInError(null);
              }}
            >
              <TabsList className="grid h-auto w-full grid-cols-3">
                {audiences.map((item) => (
                  <TabsTrigger
                    key={item.value}
                    value={item.value}
                    className="h-auto min-w-0 flex-col items-center gap-0.5 px-2.5 py-2 text-center whitespace-normal"
                  >
                    <span>{item.label}</span>
                    <span
                      lang={item.sublabelLang}
                      className="text-[11px] font-normal tracking-normal text-muted-foreground normal-case"
                    >
                      {item.sublabel}
                    </span>
                  </TabsTrigger>
                ))}
              </TabsList>
            </Tabs>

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
                    setSignInError(formatAuthError(error, "Could not load your account role."));
                  });
                }}
              />
            ) : (
              <form onSubmit={(event) => void submitDemo(event)}>
                <FieldGroup className="gap-3.5">
                  {demoListId && (
                    <datalist id={demoListId}>
                      {quickAccounts.map((account) => (
                        <option key={account.value} value={account.value} />
                      ))}
                    </datalist>
                  )}
                  {audience.fields.map((field, index) => (
                    <Field key={`${audience.value}-${field.id}`}>
                      <FieldLabel htmlFor={field.id}>{field.label}</FieldLabel>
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
                          value={activeIdentity}
                          onChange={(event) =>
                            setIdentityOverrides((prev) => ({
                              ...prev,
                              [audience.value]: event.target.value,
                            }))
                          }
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
                      {index === 0 && quickAccounts.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-1">
                          <span className="text-[11px] font-medium text-muted-foreground">
                            Demo profiles:
                          </span>
                          {quickAccounts.map((account) => (
                            <Button
                              key={account.value}
                              type="button"
                              size="xs"
                              variant={activeIdentity === account.value ? "secondary" : "outline"}
                              onClick={() =>
                                setIdentityOverrides((prev) => ({
                                  ...prev,
                                  [audience.value]: account.value,
                                }))
                              }
                            >
                              {account.label}
                            </Button>
                          ))}
                        </div>
                      )}
                    </Field>
                  ))}
                  <Field>
                    <Button type="submit" size="lg" disabled={signingIn}>
                      {signingIn ? "Signing in…" : "Sign in"}
                    </Button>
                    <FieldDescription className="text-xs">{audience.hint}</FieldDescription>
                  </Field>
                </FieldGroup>
              </form>
            )}
          </CardContent>
          <CardFooter className="flex-col items-start gap-1.5 border-t border-border/60 pt-4 text-xs leading-relaxed text-muted-foreground">
            <Eyebrow className="text-[10px]">Other ways in</Eyebrow>
            <p>
              <strong className="font-medium text-foreground">Citizens</strong> sign in using NIC
              and SMS code. <strong className="font-medium text-foreground">Businesses</strong> sign
              in as partners, or{" "}
              <button
                type="button"
                onClick={() => setShowApply(true)}
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                apply for partner access
              </button>
              .
            </p>
            <p className="text-[11px]">
              Authenticated via the government identity server (seeded profiles enabled in demo).
            </p>
          </CardFooter>
        </Card>
      </main>

      <Sheet open={showApply} onOpenChange={setShowApply}>
        <SheetContent
          side="right"
          className="flex w-full flex-col gap-0 p-0 data-[side=right]:sm:max-w-lg"
        >
          <SheetHeader className="border-b border-border/60 px-6 py-4">
            <SheetTitle>Apply to become a CeylonGate partner</SheetTitle>
            <SheetDescription>
              A platform admin reviews your application and sets your scopes and rate limit.
            </SheetDescription>
          </SheetHeader>
          <form onSubmit={submitApplication} className="flex min-h-0 flex-1 flex-col">
            <div className="flex-1 overflow-y-auto px-6 py-4">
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
                      Reference <span className="font-mono">{applyPartner.data.id}</span> · status:{" "}
                      {applyPartner.data.status}.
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
                  <div className="grid gap-2.5 sm:grid-cols-2">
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
                        <FieldLabel
                          htmlFor={`apply-${scope}`}
                          className="font-mono text-xs font-normal"
                        >
                          {scope}
                        </FieldLabel>
                      </Field>
                    ))}
                  </div>
                </FieldSet>
              </FieldGroup>
            </div>
            <SheetFooter className="flex-row gap-2 border-t border-border/60 px-6 py-4">
              <Button
                type="submit"
                disabled={applyPartner.isPending || requestedScopes.length === 0}
              >
                {applyPartner.isPending ? "Submitting…" : "Submit application"}
              </Button>
              <Button type="button" variant="outline" onClick={() => setShowApply(false)}>
                Close
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </PortalShell>
  );
}
