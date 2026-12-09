import type { ReactNode } from "react";
import { Link } from "react-router";
import { ArrowLeft } from "lucide-react";
import sigiriyaArt from "@/assets/sigiriya-login-backdrop.jpg";
import { Brand, BrandText, GovernmentLine, IdentityStrip } from "@/components/brand";
import { LanguageSwitcher } from "@/components/language-switcher";
import { SkipToContent } from "@/components/portal-layout";
import { Eyebrow } from "@/components/typography";
import { useI18n } from "@/lib/i18n/context";
import { cn } from "@/lib/utils";

const COLUMN_WIDTH = {
  narrow: "max-w-[440px]",
  medium: "max-w-[520px] lg:max-w-[720px] 2xl:max-w-[800px]",
  wide: "max-w-[680px] lg:max-w-[820px] 2xl:max-w-[900px]",
  /** Sign in: headline above the card, side by side with it from `xl` up. */
  hero: "max-w-[440px] mx-auto xl:grid xl:max-w-[1320px] xl:grid-cols-[minmax(0,1fr)_420px] xl:items-center xl:justify-between xl:gap-x-16",
} as const;

/**
 * Frame for every signed-out page (sign in, get access, partner application,
 * sign-in callback): the Sigiriya art fills the page and fades into the
 * background, with one centred column floating in the open sky.
 */
export function AuthLayout({
  width = "narrow",
  children,
}: {
  width?: keyof typeof COLUMN_WIDTH;
  children: ReactNode;
}) {
  const { locale, t } = useI18n();
  return (
    <div className="relative isolate flex min-h-dvh flex-col">
      <AuthBackdrop hero={width === "hero"} />
      <SkipToContent />
      <IdentityStrip />
      <header className="flex items-center justify-between gap-3 px-5 py-3 sm:px-8 sm:py-4">
        <div className="flex min-w-0 items-center gap-3">
          <Brand />
          <span className="hidden border-l border-foreground/15 pl-3 lg:inline">
            <GovernmentLine />
          </span>
        </div>
        <LanguageSwitcher />
      </header>
      <main
        id="main-content"
        tabIndex={-1}
        lang={locale}
        className={cn(
          "flex flex-1 flex-col items-center px-4 pt-6 pb-16 outline-none sm:px-8 sm:pt-[max(2rem,6vh)] sm:pb-24",
          // The art is sized by the screen height, so the rock ends near 52vh and
          // the text tucks in beside it, over the faded forest:
          // the headline starts just past it and the card sits on the right.
          width === "hero" &&
            "xl:items-stretch xl:justify-center xl:pt-4 xl:pr-[max(2rem,4vw)] xl:pb-10 xl:pl-[max(3vw,42vh)]",
        )}
      >
        <div className={cn("flex w-full flex-col gap-6", COLUMN_WIDTH[width])}>{children}</div>
      </main>
      <footer className="flex flex-wrap gap-x-6 gap-y-1 px-5 pt-3 pb-[max(0.875rem,env(safe-area-inset-bottom,0px))] text-xs text-white/90 [text-shadow:0_1px_3px_rgb(0_0_0/0.6)] sm:px-8">
        <span>{t("common.sandboxNotice")}</span>
        <span>{t("common.privacyNotice")}</span>
      </footer>
    </div>
  );
}

/**
 * Fixed art behind the page. From `lg` it is sized by the screen height and
 * anchored bottom-left, starting just below the header so the fresco never runs
 * up behind it; its right side fades into the background instead of being
 * cropped on wide screens. Smaller screens show only the rock and forest as a
 * band along the bottom.
 */
function AuthBackdrop({ hero }: { hero: boolean }) {
  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-background select-none"
    >
      <div
        className={cn(
          "absolute inset-x-0 bottom-0 h-[42vh] [mask-image:linear-gradient(to_bottom,transparent_30%,black_72%)]",
          "lg:right-auto lg:aspect-[2720/1530] lg:h-[calc(100%-3.5rem)] lg:[mask-image:linear-gradient(to_right,black_55%,transparent_98%),linear-gradient(to_bottom,transparent,black_14%)] lg:[mask-composite:intersect]",
        )}
      >
        <img
          src={sigiriyaArt}
          alt=""
          decoding="async"
          fetchPriority="high"
          className="size-full object-cover object-[left_bottom] saturate-[0.92]"
        />
        {/* Shade along the bottom for the white footer text. */}
        <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-[#1c0f0c]/55 to-transparent" />
      </div>
      {/* Soft light behind the centre column keeps text crisp where the art is busiest. */}
      <div
        className={cn(
          "absolute inset-0 hidden bg-[radial-gradient(ellipse_38%_55%_at_50%_42%,var(--background)_20%,transparent_100%)] opacity-80 lg:block",
          hero &&
            "xl:bg-[radial-gradient(ellipse_36%_46%_at_40%_50%,var(--background)_30%,transparent_100%)] xl:opacity-90",
        )}
      />
    </div>
  );
}

/** The frosted panel that holds each page's working content. */
export function AuthCard({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <section
      className={cn(
        "flex flex-col gap-6 bg-background/90 p-5 shadow-[0_30px_80px_-30px_rgb(28_15_12/0.35)] ring-1 ring-foreground/[0.06] backdrop-blur-xl sm:p-8 [@media(max-height:900px)]:sm:gap-5 [@media(max-height:900px)]:sm:p-6",
        className,
      )}
    >
      {children}
    </section>
  );
}

/** Heading at the top of a card: optional back link, eyebrow, title and lead text. */
export function AuthHeading({
  backTo,
  backLabel,
  eyebrow,
  title,
  description,
  level = 1,
}: {
  backTo?: string;
  backLabel?: string;
  eyebrow?: string;
  title: string;
  description?: string;
  level?: 1 | 2;
}) {
  const Heading = level === 1 ? "h1" : "h2";
  return (
    <header className="flex flex-col gap-1.5">
      {backTo && backLabel && (
        <Link
          to={backTo}
          className="mb-3 inline-flex items-center gap-1.5 self-start text-[13px] font-medium text-muted-foreground transition-colors hover:text-foreground"
        >
          <ArrowLeft className="size-3.5" aria-hidden="true" />
          {backLabel}
        </Link>
      )}
      {eyebrow && <Eyebrow>{eyebrow}</Eyebrow>}
      <Heading
        className={cn(
          "leading-[1.15] font-semibold tracking-[-0.02em] text-balance",
          level === 1 ? "text-[1.625rem] sm:text-[1.875rem]" : "text-xl sm:text-2xl",
        )}
      >
        <BrandText>{title}</BrandText>
      </Heading>
      {description && (
        <p className="text-[15px] leading-relaxed text-muted-foreground">
          <BrandText>{description}</BrandText>
        </p>
      )}
    </header>
  );
}
