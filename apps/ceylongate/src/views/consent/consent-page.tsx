import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { ChoiceToggle } from "@/components/choice-toggle";
import { DataSourceBadge } from "@/components/data-source-badge";
import { GovHeader, PortalShell, SANDBOX_NOTICE } from "@/components/portal-layout";
import { Note, PageHeader, StepIndex } from "@/components/typography";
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
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Item,
  ItemContent,
  ItemDescription,
  ItemGroup,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item";
import { isWso2Configured, signInDemo, useStoredAuth } from "@/lib/auth";
import { formatColomboDate, formatColomboDateTime, padIndex } from "@/lib/format";
import { useAccessToken, useAnswerConsent, useConsentRequest } from "@/lib/queries";

const languages = [
  { value: "en", label: "English" },
  { value: "de", label: "Deutsch" },
  { value: "si", label: "සිංහල", lang: "si" },
  { value: "ta", label: "தமிழ்", lang: "ta" },
];

const demoItems = [
  {
    label: "Book 3 train seats",
    detail: "Kandy → Ella · Sat 5 Dec · 08:45 · 1st class",
    owner: "Sri Lanka Railways",
  },
  {
    label: "Book a Yala safari permit",
    detail: "Block 5 · Sun 6 Dec · morning · 3 people",
    owner: "Department of Wildlife Conservation",
  },
  {
    label: "Apply for travel authorisation (ETA)",
    detail: "Anna, Jonas and Lena Müller · arriving 3 Dec, leaving 10 Dec",
    owner: "Department of Immigration and Emigration · an officer may review it",
  },
];

const disclosures = [
  {
    heading: "Partner will receive",
    text: "Booking numbers, the permit number and the ETA outcome.",
  },
  {
    heading: "Stays with the government",
    text: "Your passport details, travel history and any officer notes.",
  },
  {
    heading: "You can stop this",
    text: "Withdraw at any time. Every use is recorded and you can see it.",
  },
];

export function ConsentPage() {
  const { requestId } = useParams();
  const navigate = useNavigate();
  const [language, setLanguage] = useState("en");
  const [demoAnswer, setDemoAnswer] = useState<"pending" | "allowed" | "declined">("pending");
  const [guestEmail, setGuestEmail] = useState("anna@example.de");
  const [signInError, setSignInError] = useState<string | null>(null);
  const [signingIn, setSigningIn] = useState(false);

  const isPreview = !requestId || requestId === "demo";
  const auth = useStoredAuth();
  const token = useAccessToken();
  const consentQuery = useConsentRequest(isPreview ? undefined : requestId);
  const answerConsent = useAnswerConsent();

  async function handleDemoGuestSignIn(event: FormEvent) {
    event.preventDefault();
    setSigningIn(true);
    setSignInError(null);
    try {
      await signInDemo({ email: guestEmail.trim() });
    } catch (error) {
      setSignInError(error instanceof Error ? error.message : "Sign-in failed.");
    } finally {
      setSigningIn(false);
    }
  }

  const consent = consentQuery.data;
  const items = isPreview ? demoItems : (consent?.items ?? []);
  const status = isPreview ? demoAnswer : (consent?.status ?? "pending");

  return (
    <PortalShell
      header={
        <GovHeader
          subtitle={
            <span className="text-xs text-muted-foreground">
              CeylonGate consent · this page is run by the government, not the partner
            </span>
          }
        >
          {auth && <span className="text-xs text-foreground">Signed in as {auth.displayName}</span>}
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
          <span>Shown for the guest, served from the government domain.</span>
          <span>{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main className="mx-auto flex w-full max-w-5xl flex-1 flex-col gap-6 px-4 py-10 sm:px-6">
        {!isPreview && !token ? (
          <Card className="mx-auto w-full max-w-md">
            <CardHeader>
              <CardTitle>Sign in to review this consent request</CardTitle>
              <CardDescription>
                Verify your identity with the government before approving partner access.
              </CardDescription>
            </CardHeader>
            <CardContent>
              {isWso2Configured() ? (
                <Button
                  type="button"
                  size="lg"
                  onClick={() =>
                    navigate(`/login?returnTo=${encodeURIComponent(`/consent/${requestId}`)}`)
                  }
                >
                  Continue to government sign-in
                </Button>
              ) : (
                <form onSubmit={(event) => void handleDemoGuestSignIn(event)}>
                  <FieldGroup>
                    {signInError && (
                      <Alert variant="destructive">
                        <AlertDescription>{signInError}</AlertDescription>
                      </Alert>
                    )}
                    <Field>
                      <FieldLabel htmlFor="guest-email">Guest email (demo mode)</FieldLabel>
                      <Input
                        id="guest-email"
                        name="email"
                        type="email"
                        required
                        autoCorrect="off"
                        autoCapitalize="none"
                        spellCheck={false}
                        value={guestEmail}
                        onChange={(event) => setGuestEmail(event.target.value)}
                      />
                    </Field>
                    <Button type="submit" size="lg" disabled={signingIn}>
                      {signingIn ? "Signing in…" : "Continue as guest"}
                    </Button>
                  </FieldGroup>
                </form>
              )}
            </CardContent>
          </Card>
        ) : (
          <>
            <PageHeader
              eyebrow={
                isPreview
                  ? "Preview · Cinnamon Life Concierge"
                  : `Request from ${consent?.partner_name ?? "partner"}${consent?.partner_since ? ` · approved since ${formatColomboDate(consent.partner_since)}` : ""}`
              }
              title={
                isPreview
                  ? "Cinnamon Life asks to do three things for you"
                  : `${consent?.partner_name ?? "Partner"} asks to act on your behalf`
              }
              description={
                isPreview
                  ? "Only these, only for this trip, for the next 30 minutes."
                  : `${consent?.purpose ?? ""} · valid for ${consent?.lifetime_minutes ?? 30} minutes.`
              }
              action={!isPreview && <DataSourceBadge live={Boolean(consent)} />}
            />

            {consentQuery.error && (
              <Alert variant="destructive">
                <AlertTitle>Could not load consent request</AlertTitle>
                <AlertDescription>{consentQuery.error.message}</AlertDescription>
              </Alert>
            )}

            <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
              <Card>
                <CardHeader>
                  <CardTitle>What you are allowing</CardTitle>
                  {consent?.travellers && consent.travellers.length > 0 && (
                    <CardDescription>Travellers: {consent.travellers.join(", ")}</CardDescription>
                  )}
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  {answerConsent.error && (
                    <Alert variant="destructive">
                      <AlertDescription>{answerConsent.error.message}</AlertDescription>
                    </Alert>
                  )}
                  {items.length > 0 ? (
                    <ItemGroup>
                      {items.map((item, index) => (
                        <Item key={`${item.label}-${index}`} variant="outline">
                          <ItemMedia>
                            <StepIndex>{padIndex(index)}</StepIndex>
                          </ItemMedia>
                          <ItemContent>
                            <ItemTitle className="text-sm">{item.label}</ItemTitle>
                            <ItemDescription className="text-foreground">
                              {item.detail}
                            </ItemDescription>
                            <ItemDescription>{item.owner}</ItemDescription>
                          </ItemContent>
                        </Item>
                      ))}
                    </ItemGroup>
                  ) : (
                    <Note>Loading consent items…</Note>
                  )}
                </CardContent>
                <CardFooter className="gap-2">
                  {status === "pending" ? (
                    <>
                      <Button
                        type="button"
                        size="lg"
                        disabled={answerConsent.isPending}
                        onClick={() =>
                          isPreview
                            ? setDemoAnswer("allowed")
                            : answerConsent.mutate({ id: requestId, answer: "approve" })
                        }
                      >
                        Allow these {items.length}
                      </Button>
                      <Button
                        type="button"
                        size="lg"
                        variant="outline"
                        disabled={answerConsent.isPending}
                        onClick={() =>
                          isPreview
                            ? setDemoAnswer("declined")
                            : answerConsent.mutate({ id: requestId, answer: "deny" })
                        }
                      >
                        Decline
                      </Button>
                    </>
                  ) : (
                    <Alert role="status">
                      <AlertTitle>
                        {status === "allowed" || status === "approved" ? "Allowed" : "Declined"}
                      </AlertTitle>
                      <AlertDescription>
                        {status === "allowed" || status === "approved"
                          ? `${consent?.consent_id ? `Consent ${consent.consent_id} active` : "Consent granted"}${consent?.expires_at ? ` until ${formatColomboDateTime(consent.expires_at)}` : ""}. You can return to the partner app now.`
                          : "Nothing was shared with the partner."}
                      </AlertDescription>
                    </Alert>
                  )}
                </CardFooter>
              </Card>

              <div className="flex flex-col gap-4">
                {disclosures.map((item) => (
                  <Card key={item.heading} size="sm">
                    <CardHeader>
                      <CardTitle>{item.heading}</CardTitle>
                      <CardDescription>{item.text}</CardDescription>
                    </CardHeader>
                  </Card>
                ))}
              </div>
            </div>
          </>
        )}
      </main>
    </PortalShell>
  );
}
