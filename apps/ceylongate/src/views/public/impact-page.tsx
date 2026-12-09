import { Link } from "react-router";
import { ArrowLeft } from "lucide-react";
import { Brand, GovernmentLine, IdentityStrip } from "@/components/brand";
import { ImpactPanel } from "@/components/impact-panel";
import { LanguageSwitcher } from "@/components/language-switcher";
import { PageHeader } from "@/components/typography";
import { buttonVariants } from "@/components/ui/button";
import { useI18n } from "@/lib/i18n/context";
import { usePublicImpact } from "@/lib/queries/admin";
import { usePageTitle } from "@/views/login/use-page-title";

export function PublicImpactPage() {
  const { t } = useI18n();
  usePageTitle(t("impact.title"));
  const impact = usePublicImpact();

  return (
    <div className="flex min-h-dvh flex-col bg-background">
      <IdentityStrip />
      <header className="border-b border-border/60 bg-card/80 backdrop-blur">
        <div className="mx-auto flex w-full max-w-screen-2xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-0.5">
            <Brand to="/login" />
            <GovernmentLine />
          </div>
          <div className="flex items-center gap-3">
            <LanguageSwitcher />
            <Link to="/login" className={buttonVariants({ variant: "outline", size: "sm" })}>
              <ArrowLeft className="size-3.5" aria-hidden="true" />
              {t("impact.backToLogin")}
            </Link>
          </div>
        </div>
      </header>

      <main
        id="main-content"
        tabIndex={-1}
        className="mx-auto flex w-full max-w-screen-2xl flex-1 flex-col gap-6 px-4 py-6 sm:px-6 lg:px-8"
      >
        <PageHeader
          eyebrow={t("impact.eyebrow")}
          title={t("impact.title")}
          description={t("impact.description", { min: impact.data?.min_count ?? 5 })}
        />
        <ImpactPanel data={impact.data} isPending={impact.isPending} error={impact.error} />
      </main>
    </div>
  );
}
