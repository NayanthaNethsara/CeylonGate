import type { ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Eyebrow } from "@/components/typography";
import { useI18n } from "@/lib/i18n/context";

/**
 * Frame for the signed-out pages (sign in, get access, partner application):
 * explanatory text on the left, the working panel on the right, with wide
 * side margins and a clear gap between the two columns.
 */
export function AuthShell({ intro, children }: { intro: ReactNode; children: ReactNode }) {
  return (
    <SignedOutFrame className="grid content-start items-start gap-6 sm:gap-10 lg:grid-cols-[minmax(0,560px)_minmax(380px,440px)] lg:justify-between lg:gap-24 lg:pt-[10vh]">
      <section className="flex flex-col gap-3 sm:gap-5 lg:pt-4">{intro}</section>
      <div className="min-w-0">{children}</div>
    </SignedOutFrame>
  );
}

/** Header, footer and side margins shared by every signed-out page. */
export function SignedOutFrame({
  className = "",
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  const { locale, t } = useI18n();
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
        className={`mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-10 sm:py-10 lg:px-16 lg:py-14 xl:px-24 ${className}`}
      >
        {children}
      </main>
    </PortalShell>
  );
}

export function AuthIntro({
  eyebrow,
  title,
  description,
  children,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
}) {
  return (
    <>
      <Eyebrow>{eyebrow}</Eyebrow>
      <h1 className="text-[clamp(1.5rem,1.2rem+1.5vw,2.5rem)] leading-[1.2] font-semibold tracking-[-0.02em] text-balance">
        {title}
      </h1>
      {/* Phones keep only the title above the form; the rest appears from sm/lg up. */}
      <p className="hidden text-[15px] leading-relaxed text-muted-foreground sm:block">
        {description}
      </p>
      {children && <div className="hidden flex-col gap-5 lg:flex">{children}</div>}
    </>
  );
}
