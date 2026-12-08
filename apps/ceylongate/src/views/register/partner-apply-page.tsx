import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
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
import { Textarea } from "@/components/ui/textarea";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { useApplyPartner } from "@/lib/queries";
import { SignedOutFrame } from "@/views/login/auth-shell";
import { usePageTitle } from "@/views/login/use-page-title";
import { RegisterHeading } from "@/views/register/register-page";

/** Access a partner can ask for, grouped by the service that grants it. */
const SCOPE_GROUPS: {
  serviceKey: TranslationKey;
  scopes: { scope: string; labelKey: TranslationKey }[];
}[] = [
  {
    serviceKey: "login.apply.service.railways",
    scopes: [
      { scope: "railways:read", labelKey: "login.apply.scope.read" },
      { scope: "railways:book", labelKey: "login.apply.scope.book" },
    ],
  },
  {
    serviceKey: "login.apply.service.wildlife",
    scopes: [
      { scope: "wildlife:read", labelKey: "login.apply.scope.read" },
      { scope: "wildlife:book", labelKey: "login.apply.scope.book" },
      { scope: "wildlife:group.request", labelKey: "login.apply.scope.group" },
    ],
  },
  {
    serviceKey: "login.apply.service.immigration",
    scopes: [{ scope: "immigration:eta.submit", labelKey: "login.apply.scope.eta" }],
  },
];

const DEFAULT_SCOPES = ["railways:read", "railways:book", "wildlife:read", "wildlife:book"];

/** Application form for businesses that want partner access. */
export function PartnerApplyPage() {
  const { t, localizeApiError } = useI18n();
  const [partnerName, setPartnerName] = useState("");
  const [contact, setContact] = useState("");
  const [purpose, setPurpose] = useState("");
  const [agentCardUrl, setAgentCardUrl] = useState("");
  const [requestedScopes, setRequestedScopes] = useState<string[]>(DEFAULT_SCOPES);
  const applyPartner = useApplyPartner();
  usePageTitle(t("login.apply.title"));

  function toggleScope(scope: string, checked: boolean) {
    setRequestedScopes((current) =>
      checked ? [...current, scope] : current.filter((item) => item !== scope),
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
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
    <SignedOutFrame className="flex flex-col gap-10">
      <RegisterHeading
        backTo="/register"
        backLabel={t("register.backToOptions")}
        eyebrow={t("login.apply.eyebrow")}
        title={t("login.apply.title")}
        description={t("login.apply.description")}
      />
      {applyPartner.data ? (
        <Card className="max-w-2xl">
          <CardContent className="flex flex-col gap-4">
            <Alert role="status">
              <AlertTitle>{t("login.apply.submittedTitle")}</AlertTitle>
              <AlertDescription>
                {t("login.apply.submittedSummary", {
                  id: applyPartner.data.id,
                  status: applyPartner.data.status,
                })}
              </AlertDescription>
            </Alert>
            <p className="text-sm leading-relaxed text-muted-foreground">
              {t("login.apply.nextBody")}
            </p>
            <Link to="/login?as=partner" className={`${buttonVariants()} self-start`}>
              {t("register.back")}
            </Link>
          </CardContent>
        </Card>
      ) : (
        <form onSubmit={submit}>
          <Card className="gap-0 py-0">
            <CardContent className="grid gap-10 p-4 sm:p-6 lg:grid-cols-2 lg:gap-16 lg:p-8">
              <section className="flex flex-col gap-5">
                <h2 className="text-base font-semibold">{t("login.apply.detailsTitle")}</h2>
                <FieldGroup className="gap-5">
                  <Field>
                    <FieldLabel htmlFor="apply-name">{t("login.apply.businessName")}</FieldLabel>
                    <Input
                      id="apply-name"
                      name="partner_name"
                      required
                      minLength={2}
                      autoComplete="organization"
                      value={partnerName}
                      onChange={(event) => setPartnerName(event.target.value)}
                    />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="apply-contact">{t("login.apply.contactEmail")}</FieldLabel>
                    <Input
                      id="apply-contact"
                      name="contact"
                      type="email"
                      required
                      autoComplete="email"
                      autoCorrect="off"
                      autoCapitalize="none"
                      spellCheck={false}
                      value={contact}
                      onChange={(event) => setContact(event.target.value)}
                    />
                  </Field>
                  <Field>
                    <FieldLabel htmlFor="apply-purpose">{t("login.apply.purpose")}</FieldLabel>
                    <Textarea
                      id="apply-purpose"
                      name="purpose"
                      required
                      rows={4}
                      value={purpose}
                      onChange={(event) => setPurpose(event.target.value)}
                    />
                    <FieldDescription className="text-xs">
                      {t("login.apply.purposeHint")}
                    </FieldDescription>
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
                      placeholder="https://agent.company.lk/agent-card.json"
                    />
                    <FieldDescription className="text-xs">
                      {t("login.apply.agentCardHint")}
                    </FieldDescription>
                  </Field>
                </FieldGroup>
              </section>

              <FieldSet className="flex flex-col gap-5">
                <div className="flex flex-col gap-1">
                  <FieldLegend className="mb-0 text-base font-semibold tracking-normal normal-case data-[variant=legend]:text-base">
                    {t("login.apply.scopes")}
                  </FieldLegend>
                  <FieldDescription className="text-xs">
                    {t("login.apply.scopesHint")}
                  </FieldDescription>
                </div>
                <div className="flex flex-col divide-y divide-border/60 border border-border/60">
                  {SCOPE_GROUPS.map((group) => (
                    <div key={group.serviceKey} className="flex flex-col gap-3 p-4">
                      <span className="text-sm font-semibold">{t(group.serviceKey)}</span>
                      {group.scopes.map(({ scope, labelKey }) => (
                        <Field key={scope} orientation="horizontal">
                          <Checkbox
                            id={`apply-${scope}`}
                            checked={requestedScopes.includes(scope)}
                            onCheckedChange={(checked) => toggleScope(scope, checked === true)}
                          />
                          <FieldLabel htmlFor={`apply-${scope}`} className="font-normal">
                            {t(labelKey)}
                          </FieldLabel>
                        </Field>
                      ))}
                    </div>
                  ))}
                </div>
              </FieldSet>
            </CardContent>

            <CardFooter className="flex flex-col items-stretch gap-4 border-t border-border/60 p-4 sm:p-6 lg:px-8">
              {applyPartner.error && (
                <Alert variant="destructive" role="alert">
                  <AlertDescription>{localizeApiError(applyPartner.error)}</AlertDescription>
                </Alert>
              )}
              <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex max-w-[70ch] flex-col gap-1">
                  <span className="text-xs font-medium text-muted-foreground">
                    {t("login.apply.nextTitle")}
                  </span>
                  <p className="text-sm leading-relaxed">{t("login.apply.nextBody")}</p>
                </div>
                <Button
                  type="submit"
                  size="lg"
                  className="w-full shrink-0 sm:w-auto"
                  disabled={applyPartner.isPending || requestedScopes.length === 0}
                >
                  {applyPartner.isPending ? t("login.apply.submitting") : t("login.apply.submit")}
                </Button>
              </div>
            </CardFooter>
          </Card>
        </form>
      )}
    </SignedOutFrame>
  );
}
