import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowUpRightIcon, LockIcon, ShieldCheckIcon, ShieldOffIcon } from "lucide-react";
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
import { formatAuthError } from "@/lib/errors";
import { formatColomboDate, formatColomboDateTime, padIndex } from "@/lib/format";
import { useAccessToken, useAnswerConsent, useConsentRequest } from "@/lib/queries";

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
    icon: ArrowUpRightIcon,
  },
  {
    heading: "Stays with the government",
    text: "Your passport details, travel history and any officer notes.",
    icon: LockIcon,
  },
  {
    heading: "You can stop this",
    text: "Withdraw at any time. Every use is recorded and you can see it.",
    icon: ShieldOffIcon,
  },
];

export function ConsentPage() {
  const { requestId } = useParams();
  const navigate = useNavigate();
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
      setSignInError(formatAuthError(error));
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
          {auth && (
            <span className="border border-border/60 bg-muted/60 px-3 py-1 text-xs font-medium text-foreground">
              Signed in as {auth.displayName}
            </span>
          )}
        </GovHeader>
      }
      footer={
        <>
          <span>Shown for the guest, served from the government domain.</span>
          <span>{SANDBOX_NOTICE}</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col justify-center gap-4 px-4 py-4 sm:px-6 lg:px-10 lg:py-5"
      >
        {!isPreview && !token ? (
          <Card className="mx-auto my-auto w-full max-w-md">
            <CardHeader className="gap-2">
              <span className="flex size-10 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                <ShieldCheckIcon className="size-5" aria-hidden="true" />
              </span>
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
                  className="w-full"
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
                    <Button type="submit" size="lg" className="w-full" disabled={signingIn}>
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
            />

            {consentQuery.error && (
              <Alert variant="destructive">
                <AlertTitle>Could not load consent request</AlertTitle>
                <AlertDescription>{consentQuery.error.message}</AlertDescription>
              </Alert>
            )}

            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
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
                            <ItemTitle>{item.label}</ItemTitle>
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
                <CardFooter className="gap-2.5">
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
                      <AlertTitle className="text-primary">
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

              <div className="flex flex-col gap-3">
                {disclosures.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Card key={item.heading} size="sm">
                      <CardHeader className="gap-1.5">
                        <div className="flex items-center gap-2">
                          <span className="flex size-7 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                            <Icon className="size-3.5" aria-hidden="true" />
                          </span>
                          <CardTitle>{item.heading}</CardTitle>
                        </div>
                        <CardDescription>{item.text}</CardDescription>
                      </CardHeader>
                    </Card>
                  );
                })}
              </div>
            </div>
          </>
        )}
      </main>
    </PortalShell>
  );
}
