import { useState, type FormEvent, type ReactNode } from "react";
import { Link } from "react-router";
import {
  CircleCheck,
  Info,
  Loader2Icon,
  Plane,
  TrainFront,
  Trees,
  type LucideIcon,
} from "lucide-react";
import { BrandText } from "@/components/brand";
import { StepIndex } from "@/components/typography";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button, buttonVariants } from "@/components/ui/button";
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
import { AuthCard, AuthHeading, AuthLayout } from "@/views/login/auth-shell";
import { usePageTitle } from "@/views/login/use-page-title";

/** Access a partner can ask for, grouped by the service that grants it. */
const SCOPE_GROUPS: {
  serviceKey: TranslationKey;
  icon: LucideIcon;
  scopes: { scope: string; labelKey: TranslationKey }[];
}[] = [
  {
    serviceKey: "login.apply.service.railways",
    icon: TrainFront,
    scopes: [
      { scope: "railways:read", labelKey: "login.apply.scope.read" },
      { scope: "railways:book", labelKey: "login.apply.scope.book" },
    ],
  },
  {
    serviceKey: "login.apply.service.wildlife",
    icon: Trees,
    scopes: [
      { scope: "wildlife:read", labelKey: "login.apply.scope.read" },
      { scope: "wildlife:book", labelKey: "login.apply.scope.book" },
      { scope: "wildlife:group.request", labelKey: "login.apply.scope.group" },
    ],
  },
  {
    serviceKey: "login.apply.service.immigration",
    icon: Plane,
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
    <AuthLayout width="wide">
      <AuthCard>
        <AuthHeading
          backTo="/register"
          backLabel={t("register.backToOptions")}
          eyebrow={t("login.apply.eyebrow")}
          title={t("login.apply.title")}
          description={t("login.apply.description")}
        />
        {applyPartner.data ? (
          <div
            role="status"
            className="flex flex-col items-start gap-4 border border-border bg-background p-6"
          >
            <span className="flex size-11 items-center justify-center bg-success/10 text-success">
              <CircleCheck className="size-5" aria-hidden="true" />
            </span>
            <div className="flex flex-col gap-1.5">
              <h2 className="text-xl font-semibold">{t("login.apply.submittedTitle")}</h2>
              <p className="font-mono text-[13px] text-foreground">
                {t("login.apply.submittedSummary", {
                  id: applyPartner.data.id,
                  status: applyPartner.data.status,
                })}
              </p>
            </div>
            <p className="text-sm leading-relaxed text-muted-foreground">
              {t("login.apply.nextBody")}
            </p>
            <Link to="/login?as=partner" className={`${buttonVariants()} mt-2`}>
              {t("register.back")}
            </Link>
          </div>
        ) : (
          <form onSubmit={submit} className="flex flex-col gap-10">
            <section className="flex flex-col gap-5">
              <SectionTitle step={1}>{t("login.apply.detailsTitle")}</SectionTitle>
              <FieldGroup className="gap-5">
                <div className="grid gap-5 sm:grid-cols-2">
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
                </div>
                <Field>
                  <FieldLabel htmlFor="apply-purpose">
                    <span>
                      <BrandText>{t("login.apply.purpose")}</BrandText>
                    </span>
                  </FieldLabel>
                  <Textarea
                    id="apply-purpose"
                    name="purpose"
                    required
                    rows={3}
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
                    <BrandText>{t("login.apply.agentCardHint")}</BrandText>
                  </FieldDescription>
                </Field>
              </FieldGroup>
            </section>

            <FieldSet className="flex flex-col gap-5">
              <div className="flex flex-col gap-1.5">
                <FieldLegend className="mb-0">
                  <SectionTitle step={2}>{t("login.apply.scopes")}</SectionTitle>
                </FieldLegend>
                <FieldDescription className="pl-9 text-xs">
                  {t("login.apply.scopesHint")}
                </FieldDescription>
              </div>
              <div className="flex flex-col divide-y divide-border border border-border">
                {SCOPE_GROUPS.map((group) => {
                  const Icon = group.icon;
                  return (
                    <div
                      key={group.serviceKey}
                      className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start sm:gap-6"
                    >
                      <span className="flex items-center gap-2.5 text-sm font-semibold text-foreground sm:w-40 sm:shrink-0 sm:pt-0.5">
                        <span className="flex size-7 items-center justify-center bg-muted">
                          <Icon className="size-3.5" aria-hidden="true" />
                        </span>
                        {t(group.serviceKey)}
                      </span>
                      <div className="flex flex-col gap-3 sm:pt-1 lg:flex-row lg:flex-wrap lg:gap-x-6 lg:gap-y-2.5">
                        {group.scopes.map(({ scope, labelKey }) => (
                          <Field key={scope} orientation="horizontal" className="lg:w-auto">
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
                    </div>
                  );
                })}
              </div>
            </FieldSet>

            <div className="flex flex-col gap-5">
              {applyPartner.error && (
                <Alert variant="destructive" role="alert">
                  <AlertDescription>{localizeApiError(applyPartner.error)}</AlertDescription>
                </Alert>
              )}
              <div className="flex items-start gap-3 bg-muted/60 p-4">
                <Info className="mt-0.5 size-4 shrink-0 text-foreground/70" aria-hidden="true" />
                <div className="flex flex-col gap-1">
                  <span className="text-[13px] font-semibold text-foreground">
                    {t("login.apply.nextTitle")}
                  </span>
                  <p className="text-[13px] leading-relaxed text-muted-foreground">
                    {t("login.apply.nextBody")}
                  </p>
                </div>
              </div>
              <Button
                type="submit"
                size="lg"
                className="w-full sm:w-auto sm:self-end"
                disabled={applyPartner.isPending || requestedScopes.length === 0}
              >
                {applyPartner.isPending && (
                  <Loader2Icon className="animate-spin" aria-hidden="true" />
                )}
                {applyPartner.isPending ? t("login.apply.submitting") : t("login.apply.submit")}
              </Button>
            </div>
          </form>
        )}
      </AuthCard>
    </AuthLayout>
  );
}

/** Numbered section heading inside the application form. */
function SectionTitle({ step, children }: { step: number; children: ReactNode }) {
  return (
    <span className="flex items-center gap-3 text-base font-semibold tracking-normal text-foreground normal-case">
      <StepIndex>{step}</StepIndex>
      {children}
    </span>
  );
}
