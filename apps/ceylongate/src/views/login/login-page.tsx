import { Link } from "react-router";
import { ArrowRight, ArrowUpRight, ShieldCheck } from "lucide-react";
import { BrandText } from "@/components/brand";
import { Eyebrow } from "@/components/typography";
import { useI18n } from "@/lib/i18n/context";
import type { TranslationKey } from "@/lib/i18n/types";
import { AuthCard, AuthHeading, AuthLayout } from "@/views/login/auth-shell";
import { usePageTitle } from "@/views/login/use-page-title";
import { SignInForm } from "@/views/login/sign-in-form";

/** Sample partner business that signs in through CeylonGate, linked so demo visitors can find it. */
const DEMO_BUSINESS_URL =
  import.meta.env.NEXT_PUBLIC_DEMO_BUSINESS_URL || "https://cinnamon.thekade.tech/";

/** What each audience gets, shown beside the sign-in card on wide screens. */
const VALUE_ROWS: { titleKey: TranslationKey; descKey: TranslationKey }[] = [
  { titleKey: "login.value.assistant.title", descKey: "login.value.assistant.desc" },
  { titleKey: "login.value.business.title", descKey: "login.value.business.desc" },
  { titleKey: "login.value.officer.title", descKey: "login.value.officer.desc" },
];

const TRUST_POINTS: TranslationKey[] = [
  "login.trust.free",
  "login.trust.consent",
  "login.trust.secure",
];

/** Single sign-in page for citizens, government officers and partner businesses. */
export function LoginPage() {
  const { t } = useI18n();
  usePageTitle(t("login.cardTitle"));
  return (
    <AuthLayout width="hero">
      <div className="flex flex-col items-center gap-3 text-center sm:-mx-16 xl:mx-0 xl:items-start xl:gap-4 xl:self-center xl:text-left">
        <Eyebrow>{t("login.eyebrow")}</Eyebrow>
        <h1 className="text-[clamp(1.75rem,1.2rem+1.8vw,2.625rem)] leading-[1.1] font-semibold tracking-[-0.025em] text-balance xl:text-[clamp(2rem,0.5rem+2.2vw,3rem)]">
          {t("login.heroTitle")}
        </h1>
        <p className="hidden text-base leading-relaxed text-muted-foreground sm:block xl:max-w-[36em] xl:text-lg">
          <BrandText>{t("login.heroDescription")}</BrandText>
        </p>
        <a
          href={DEMO_BUSINESS_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="group inline-flex items-center gap-2 rounded-full bg-background/80 py-1 pr-3 pl-1 text-sm ring-1 ring-foreground/10 backdrop-blur transition-colors hover:ring-foreground/25"
        >
          <span className="rounded-full bg-foreground px-2 py-0.5 text-xs font-medium text-background">
            {t("login.demoBusiness.label")}
          </span>
          <span className="font-medium text-foreground">{t("login.demoBusiness.link")}</span>
          <ArrowUpRight
            className="size-3.5 text-foreground/70 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
            aria-hidden="true"
          />
        </a>

        <ul className="relative isolate mt-4 hidden w-full flex-col divide-y divide-border/70 border-y border-border/70 before:absolute before:-inset-x-10 before:-inset-y-3 before:-z-10 before:bg-background/75 before:[mask-image:linear-gradient(to_right,transparent,black_2.5rem,black_calc(100%-2.5rem),transparent),linear-gradient(to_bottom,transparent,black_0.75rem,black_calc(100%-0.75rem),transparent)] before:[mask-composite:intersect] before:backdrop-blur-[3px] before:content-[''] xl:flex">
          {VALUE_ROWS.map(({ titleKey, descKey }) => (
            <li key={titleKey} className="flex flex-col gap-1 py-4">
              <span className="text-[15px] font-semibold text-foreground">{t(titleKey)}</span>
              <span className="text-sm leading-relaxed text-muted-foreground">
                <BrandText>{t(descKey)}</BrandText>
              </span>
            </li>
          ))}
        </ul>

        <ul className="mt-1 hidden flex-wrap gap-x-6 gap-y-1 text-[13px] text-foreground/70 xl:[@media(min-height:1000px)]:flex">
          {TRUST_POINTS.map((key) => (
            <li key={key}>{t(key)}</li>
          ))}
        </ul>
      </div>

      <AuthCard className="xl:self-center">
        <AuthHeading
          level={2}
          title={t("login.cardTitle")}
          description={t("login.cardDescription")}
        />
        <SignInForm audiences={["citizen", "staff", "partner"]} />
        <div className="flex flex-col gap-3 border-t border-border/70 pt-5">
          <p className="text-sm text-muted-foreground">
            <BrandText>{t("login.registerPrompt")}</BrandText>{" "}
            <Link
              to="/register"
              className="group inline-flex items-center gap-1 font-medium text-foreground underline-offset-4 hover:underline"
            >
              {t("login.registerLink")}
              <ArrowRight
                className="size-3.5 transition-transform group-hover:translate-x-0.5"
                aria-hidden="true"
              />
            </Link>
          </p>
          <p className="flex items-start gap-2 text-xs leading-relaxed text-muted-foreground">
            <ShieldCheck
              className="mt-px size-3.5 shrink-0 text-foreground/60"
              aria-hidden="true"
            />
            <BrandText>{t("login.privacyNote")}</BrandText>
          </p>
          <p className="text-xs text-muted-foreground">
            <Link
              to="/impact"
              className="font-medium text-foreground underline-offset-4 hover:underline"
            >
              {t("impact.publicLink")}
            </Link>
          </p>
        </div>
      </AuthCard>
    </AuthLayout>
  );
}
