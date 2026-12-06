import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { ArrowUpRightIcon, LockIcon, ShieldCheckIcon, ShieldOffIcon } from "lucide-react";
import { LanguageSwitcher } from "@/components/language-switcher";
import { GovHeader, PortalShell } from "@/components/portal-layout";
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
import { padIndex } from "@/lib/format";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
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

const disclosureConfigs: {
  headingKey: TranslationKey;
  bodyKey: TranslationKey;
  icon: typeof ArrowUpRightIcon;
}[] = [
  {
    headingKey: "consent.disclosure.receiveTitle",
    bodyKey: "consent.disclosure.receiveBody",
    icon: ArrowUpRightIcon,
  },
  {
    headingKey: "consent.disclosure.staysTitle",
    bodyKey: "consent.disclosure.staysBody",
    icon: LockIcon,
  },
  {
    headingKey: "consent.disclosure.stopTitle",
    bodyKey: "consent.disclosure.stopBody",
    icon: ShieldOffIcon,
  },
];

export function ConsentPage() {
  const { requestId } = useParams();
  const navigate = useNavigate();
  const { locale, t, formatDate, formatDateTime, localizeAuthError, localizeApiError } = useI18n();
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
      setSignInError(localizeAuthError(error));
    } finally {
      setSigningIn(false);
    }
  }

  const consent = consentQuery.data;
  const items = isPreview ? demoItems : (consent?.items ?? []);
  const status = isPreview ? demoAnswer : (consent?.status ?? "pending");
  const partnerName = consent?.partner_name ?? "Partner";

  const approvedPrefix = consent?.consent_id
    ? t("consent.approvedActive", { id: consent.consent_id })
    : t("consent.approvedGranted");
  const approvedUntil = consent?.expires_at
    ? t("consent.approvedUntil", { time: formatDateTime(consent.expires_at) })
    : "";

  return (
    <PortalShell
      header={
        <GovHeader
          subtitle={
            <span className="text-xs text-muted-foreground">{t("consent.headerSubtitle")}</span>
          }
        >
          <LanguageSwitcher />
          {auth && (
            <span className="border border-border/60 bg-muted/60 px-3 py-1 text-xs font-medium text-foreground">
              {t("consent.signedInAs", { name: auth.displayName })}
            </span>
          )}
        </GovHeader>
      }
      footer={
        <>
          <span>{t("consent.footerDomain")}</span>
          <span>{t("common.sandboxNotice")}</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        lang={locale}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col justify-center gap-4 px-4 py-4 sm:px-6 lg:px-10 lg:py-5"
      >
        {!isPreview && !token ? (
          <Card className="mx-auto my-auto w-full max-w-md">
            <CardHeader className="gap-2">
              <span className="flex size-10 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                <ShieldCheckIcon className="size-5" aria-hidden="true" />
              </span>
              <CardTitle>{t("consent.signInTitle")}</CardTitle>
              <CardDescription>{t("consent.signInDescription")}</CardDescription>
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
                  {t("consent.continueGovSignIn")}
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
                      <FieldLabel htmlFor="guest-email">{t("consent.guestEmailLabel")}</FieldLabel>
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
                      {signingIn ? t("login.submitting") : t("consent.continueAsGuest")}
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
                  ? t("consent.eyebrowPreview")
                  : consent?.partner_since
                    ? t("consent.eyebrowPartnerSince", {
                        partner: partnerName,
                        date: formatDate(consent.partner_since),
                      })
                    : t("consent.eyebrowPartner", { partner: partnerName })
              }
              title={
                isPreview
                  ? t("consent.titlePreview")
                  : t("consent.titlePartner", { partner: partnerName })
              }
              description={
                isPreview
                  ? t("consent.descPreview")
                  : t("consent.descPartner", {
                      purpose: consent?.purpose ?? "",
                      minutes: consent?.lifetime_minutes ?? 30,
                    })
              }
            />

            {consentQuery.error && (
              <Alert variant="destructive">
                <AlertTitle>{t("consent.loadErrorTitle")}</AlertTitle>
                <AlertDescription>{localizeApiError(consentQuery.error)}</AlertDescription>
              </Alert>
            )}

            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_340px]">
              <Card>
                <CardHeader>
                  <CardTitle>{t("consent.allowingTitle")}</CardTitle>
                  {consent?.travellers && consent.travellers.length > 0 && (
                    <CardDescription>
                      {t("consent.travellers", { names: consent.travellers.join(", ") })}
                    </CardDescription>
                  )}
                </CardHeader>
                <CardContent className="flex flex-col gap-4">
                  {answerConsent.error && (
                    <Alert variant="destructive">
                      <AlertDescription>{localizeApiError(answerConsent.error)}</AlertDescription>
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
                    <Note>{t("consent.loadingItems")}</Note>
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
                        {t("consent.allowButton", { count: items.length })}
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
                        {t("consent.declineButton")}
                      </Button>
                    </>
                  ) : (
                    <Alert role="status">
                      <AlertTitle className="text-primary">
                        {status === "allowed" || status === "approved"
                          ? t("consent.approvedTitle")
                          : t("consent.declinedTitle")}
                      </AlertTitle>
                      <AlertDescription>
                        {status === "allowed" || status === "approved"
                          ? t("consent.approvedBody", {
                              prefix: approvedPrefix,
                              until: approvedUntil,
                            })
                          : t("consent.declinedBody")}
                      </AlertDescription>
                    </Alert>
                  )}
                </CardFooter>
              </Card>

              <div className="flex flex-col gap-3">
                {disclosureConfigs.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Card key={item.headingKey} size="sm">
                      <CardHeader className="gap-1.5">
                        <div className="flex items-center gap-2">
                          <span className="flex size-7 items-center justify-center border border-primary/25 bg-primary/10 text-primary">
                            <Icon className="size-3.5" aria-hidden="true" />
                          </span>
                          <CardTitle>{t(item.headingKey)}</CardTitle>
                        </div>
                        <CardDescription>{t(item.bodyKey)}</CardDescription>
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
