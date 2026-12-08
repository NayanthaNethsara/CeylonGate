import type { ReactNode } from "react";
import { GovernmentLine } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { GovHeader, PortalShell } from "@/components/portal-layout";
import { Eyebrow } from "@/components/typography";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

/**
 * Frame for the signed-out pages (sign in, get access, partner application):
 * explanatory text on the left, the working panel on the right, with wide
 * side margins and a clear gap between the two columns.
 */
export function AuthShell({
  intro,
  backdrop,
  children,
}: {
  intro: ReactNode;
  backdrop?: ReactNode;
  children: ReactNode;
}) {
  return (
    <SignedOutFrame
      backdrop={backdrop}
      className={cn(
        "relative z-10 grid content-start items-start gap-6 sm:gap-10 lg:justify-between",
        backdrop
          ? "lg:grid-cols-[minmax(0,1fr)_minmax(420px,500px)] lg:items-center lg:gap-8 xl:gap-10"
          : "lg:grid-cols-[minmax(0,560px)_minmax(380px,440px)] lg:gap-24 lg:pt-[10vh]",
      )}
    >
      <section
        className={cn(
          "flex flex-col gap-3 sm:gap-4",
          backdrop
            ? "max-w-[34rem] max-lg:[text-shadow:0_1px_12px_rgb(255_255_255/0.95)] lg:max-w-none lg:pl-[12%] xl:pl-[14%] dark:max-lg:[text-shadow:0_1px_12px_rgb(0_0_0/0.85)]"
            : "lg:pt-4",
        )}
      >
        {intro}
      </section>
      <div className="min-w-0">{children}</div>
    </SignedOutFrame>
  );
}

/** Header, footer and side margins shared by every signed-out page. */
export function SignedOutFrame({
  className = "",
  backdrop,
  children,
}: {
  className?: string;
  backdrop?: ReactNode;
  children: ReactNode;
}) {
  const { locale, t } = useI18n();
  return (
    <PortalShell
      backdrop={backdrop}
      header={
        <GovHeader
          subtitle={<GovernmentLine />}
          className={backdrop ? "border-b-0 bg-transparent backdrop-blur-none" : undefined}
        >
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
        className={cn(
          "relative z-10 mx-auto w-full flex-1 px-4 py-6 sm:px-10 sm:py-10 lg:py-14",
          backdrop
            ? "max-w-[1600px] lg:pr-8 lg:pl-12 xl:pr-10 xl:pl-16"
            : "max-w-[1440px] lg:px-16 xl:px-24",
          className,
        )}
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
      <h1 className="text-[clamp(2rem,1.5rem+2.2vw,3.25rem)] leading-[1.15] font-semibold tracking-[-0.02em] text-balance">
        {title}
      </h1>
      {/* Phones keep only the title above the form; the rest appears from sm/lg up. */}
      <p className="hidden text-base leading-relaxed text-muted-foreground sm:block sm:text-lg">
        {description}
      </p>
      {children && <div className="hidden flex-col gap-5 lg:flex">{children}</div>}
    </>
  );
}
