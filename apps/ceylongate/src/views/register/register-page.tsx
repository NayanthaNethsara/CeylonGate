import { Link } from "react-router";
import { ArrowRight, Building, Landmark, UserRound, type LucideIcon } from "lucide-react";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { cn } from "@/lib/utils";
import { AuthCard, AuthHeading, AuthLayout } from "@/views/login/auth-shell";
import { usePageTitle } from "@/views/login/use-page-title";

const OPTIONS: {
  id: string;
  icon: LucideIcon;
  titleKey: TranslationKey;
  bodyKey: TranslationKey;
  actionKey: TranslationKey;
  to: string;
  primary?: boolean;
}[] = [
  {
    id: "citizen",
    icon: UserRound,
    titleKey: "register.citizen.title",
    bodyKey: "register.citizen.body",
    actionKey: "register.signInAction",
    to: "/login?as=citizen",
  },
  {
    id: "officer",
    icon: Landmark,
    titleKey: "register.officer.title",
    bodyKey: "register.officer.body",
    actionKey: "register.signInAction",
    to: "/login?as=staff",
  },
  {
    id: "partner",
    icon: Building,
    titleKey: "register.partner.title",
    bodyKey: "register.partner.body",
    actionKey: "login.applyPartnerLink",
    to: "/register/partner",
    primary: true,
  },
];

/** Explains how each kind of user gets access; only businesses actually apply. */
export function RegisterPage() {
  const { t } = useI18n();
  usePageTitle(t("register.title"));
  return (
    <AuthLayout width="medium">
      <AuthCard>
        <AuthHeading
          backTo="/login"
          backLabel={t("register.back")}
          eyebrow={t("register.eyebrow")}
          title={t("register.title")}
          description={t("register.description")}
        />
        <ul className="flex flex-col gap-3">
          {OPTIONS.map((option) => {
            const Icon = option.icon;
            return (
              <li key={option.id}>
                <Link
                  to={option.to}
                  className={cn(
                    "group flex items-start gap-4 border bg-background p-4 transition-colors hover:border-foreground/40 hover:bg-muted/40 sm:p-5",
                    option.primary ? "border-identity/35" : "border-border",
                  )}
                >
                  <span
                    className={cn(
                      "flex size-10 shrink-0 items-center justify-center",
                      option.primary ? "bg-identity text-white" : "bg-muted text-foreground",
                    )}
                  >
                    <Icon className="size-[18px]" aria-hidden="true" />
                  </span>
                  <span className="flex min-w-0 flex-1 flex-col gap-1">
                    <span className="text-[15px] font-semibold text-foreground">
                      {t(option.titleKey)}
                    </span>
                    <span className="text-sm leading-relaxed text-muted-foreground">
                      {t(option.bodyKey)}
                    </span>
                    <span className="mt-2 inline-flex items-center gap-1 text-[13px] font-medium text-foreground">
                      <span className="inline-block first-letter:uppercase">
                        {t(option.actionKey)}
                      </span>
                      <ArrowRight
                        className="size-3.5 transition-transform group-hover:translate-x-0.5"
                        aria-hidden="true"
                      />
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </AuthCard>
    </AuthLayout>
  );
}
