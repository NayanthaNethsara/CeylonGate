import type { ReactNode } from "react";
import { Link } from "react-router";
import { Eyebrow } from "@/components/typography";
import { buttonVariants } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { SignedOutFrame } from "@/views/login/auth-shell";
import { usePageTitle } from "@/views/login/use-page-title";

const OPTIONS: {
  id: string;
  titleKey: TranslationKey;
  bodyKey: TranslationKey;
  actionKey: TranslationKey;
  to: string;
  primary?: boolean;
}[] = [
  {
    id: "citizen",
    titleKey: "register.citizen.title",
    bodyKey: "register.citizen.body",
    actionKey: "register.signInAction",
    to: "/login?as=citizen",
  },
  {
    id: "officer",
    titleKey: "register.officer.title",
    bodyKey: "register.officer.body",
    actionKey: "register.signInAction",
    to: "/login?as=staff",
  },
  {
    id: "partner",
    titleKey: "register.partner.title",
    bodyKey: "register.partner.body",
    actionKey: "login.applyPartnerLink",
    to: "/register/partner",
    primary: true,
  },
];

/** Page heading shared by the registration pages: back link, title and lead text. */
export function RegisterHeading({
  backTo,
  backLabel,
  eyebrow,
  title,
  description,
  children,
}: {
  backTo: string;
  backLabel: string;
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <header className="flex flex-col gap-3">
      <Link
        to={backTo}
        className="mb-2 self-start text-sm font-medium text-primary underline-offset-4 hover:underline sm:mb-4"
      >
        ← {backLabel}
      </Link>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h1 className="text-[clamp(1.75rem,1.2rem+1.5vw,2.5rem)] leading-[1.2] font-semibold tracking-[-0.02em] text-balance">
        {title}
      </h1>
      <p className="max-w-[65ch] text-[15px] leading-relaxed text-muted-foreground">
        {description}
      </p>
      {children}
    </header>
  );
}

/** Explains how each kind of user gets access; only businesses actually apply. */
export function RegisterPage() {
  const { t } = useI18n();
  usePageTitle(t("register.title"));
  return (
    <SignedOutFrame className="flex flex-col gap-10">
      <RegisterHeading
        backTo="/login"
        backLabel={t("register.back")}
        eyebrow={t("register.eyebrow")}
        title={t("register.title")}
        description={t("register.description")}
      />
      <ul className="grid gap-6 md:grid-cols-3">
        {OPTIONS.map((option) => (
          <li
            key={option.id}
            className={`flex flex-col gap-3 border bg-card p-5 sm:p-6 ${
              option.primary ? "border-foreground/40" : "border-border/60"
            }`}
          >
            <h2 className="text-lg font-semibold">{t(option.titleKey)}</h2>
            <p className="text-sm leading-relaxed text-muted-foreground">{t(option.bodyKey)}</p>
            <Link
              to={option.to}
              className={`${buttonVariants({
                variant: option.primary ? "default" : "secondary",
              })} mt-auto self-start`}
            >
              {t(option.actionKey)}
            </Link>
          </li>
        ))}
      </ul>
    </SignedOutFrame>
  );
}
