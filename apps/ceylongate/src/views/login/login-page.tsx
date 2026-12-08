import { useState, type FormEvent } from "react";
import { GovernmentLine } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Eyebrow } from "@/components/typography";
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
import { Field, FieldGroup, FieldLabel, FieldLegend, FieldSet } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/lib/i18n/context";
import { useApplyPartner } from "@/lib/queries";
import { SignInForm } from "@/views/login/sign-in-form";

const APPLICATION_SCOPES = [
  "railways:read",
  "railways:book",
  "wildlife:read",
  "wildlife:book",
  "immigration:eta.submit",
  "wildlife:group.request",
];

/** Single sign-in page for citizens, government officers and partner businesses. */
export function LoginPage() {
  const { locale, t, localizeApiError } = useI18n();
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

  return (
    <PortalShell
      header={
        <GovHeader subtitle={<GovernmentLine />}>
          <LanguageSwitcher />
        </GovHeader>
      }
      footer={
        <>
          <span>{t("common.sandboxNotice")}</span>
          <span>{t("common.privacyNotice")}</span>
        </>
      }
    >
      <main
        id="main-content"
        tabIndex={-1}
        lang={locale}
        className="mx-auto grid w-full max-w-6xl flex-1 content-start items-start gap-10 px-4 py-10 sm:px-6 lg:grid-cols-[minmax(0,1fr)_420px] lg:gap-20 lg:px-8 lg:pt-[12vh]"
      >
        <section className="flex max-w-xl flex-col gap-5 lg:pt-6">
          <Eyebrow>{t("login.eyebrow")}</Eyebrow>
          <h1 className="text-[clamp(1.75rem,1.2rem+1.5vw,2.5rem)] leading-[1.2] font-semibold tracking-[-0.02em] text-balance">
            {t("login.heroTitle")}
          </h1>
          <p className="text-[15px] leading-relaxed text-muted-foreground">
            {t("login.heroDescription")}
          </p>
          <dl className="mt-3 flex flex-col gap-1.5 border-t border-border/60 pt-5 text-sm">
            <dt className="text-xs font-medium text-muted-foreground">
              {t("login.servicesTitle")}
            </dt>
            <dd className="leading-relaxed text-foreground">{t("login.servicesList")}</dd>
          </dl>
          <p className="text-[13px] leading-relaxed text-muted-foreground">
            {t("login.privacyNote")}
          </p>
        </section>

        <Card size="sm" className="gap-4">
          <CardHeader>
            <CardTitle className="text-base">{t("login.cardTitle")}</CardTitle>
            <CardDescription>{t("login.cardDescription")}</CardDescription>
          </CardHeader>
          <CardContent>
            <SignInForm audiences={["citizen", "staff", "partner"]} />
          </CardContent>
          <CardFooter className="flex-col items-stretch gap-2 border-t border-border/60 pt-4 text-xs leading-relaxed text-muted-foreground">
            <Eyebrow className="text-[10px]">{t("login.otherWaysTitle")}</Eyebrow>
            <p>
              {t("login.partnerPrompt")}{" "}
              <button
                type="button"
                onClick={() => setShowApply(true)}
                className="font-medium text-primary underline-offset-4 hover:underline"
              >
                {t("login.applyPartnerLink")}
              </button>
            </p>
            <p className="text-[11px]">{t("login.authFootnote")}</p>
          </CardFooter>
        </Card>
      </main>

      <Sheet open={showApply} onOpenChange={setShowApply}>
        <SheetContent
          side="right"
          className="flex w-full flex-col gap-0 p-0 data-[side=right]:sm:max-w-lg"
        >
          <SheetHeader className="border-b border-border/60 px-6 py-4">
            <SheetTitle>{t("login.apply.title")}</SheetTitle>
            <SheetDescription>{t("login.apply.description")}</SheetDescription>
          </SheetHeader>
          <form onSubmit={submitApplication} className="flex min-h-0 flex-1 flex-col">
            <div className="flex-1 overflow-y-auto px-6 py-4">
              <FieldGroup>
                {applyPartner.error && (
                  <Alert variant="destructive">
                    <AlertDescription>{localizeApiError(applyPartner.error)}</AlertDescription>
                  </Alert>
                )}
                {applyPartner.data && (
                  <Alert role="status">
                    <AlertTitle>{t("login.apply.submittedTitle")}</AlertTitle>
                    <AlertDescription>
                      {t("login.apply.submittedSummary", {
                        id: applyPartner.data.id,
                        status: applyPartner.data.status,
                      })}
                    </AlertDescription>
                  </Alert>
                )}
                <Field>
                  <FieldLabel htmlFor="apply-name">{t("login.apply.businessName")}</FieldLabel>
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
                  <FieldLabel htmlFor="apply-contact">{t("login.apply.contactEmail")}</FieldLabel>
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
                  <FieldLabel htmlFor="apply-purpose">{t("login.apply.purpose")}</FieldLabel>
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
                  <FieldLabel htmlFor="apply-card">{t("login.apply.agentCard")}</FieldLabel>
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
                  <FieldLegend variant="label">{t("login.apply.scopes")}</FieldLegend>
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
                {applyPartner.isPending ? t("login.apply.submitting") : t("login.apply.submit")}
              </Button>
              <Button type="button" variant="outline" onClick={() => setShowApply(false)}>
                {t("common.close")}
              </Button>
            </SheetFooter>
          </form>
        </SheetContent>
      </Sheet>
    </PortalShell>
  );
}
