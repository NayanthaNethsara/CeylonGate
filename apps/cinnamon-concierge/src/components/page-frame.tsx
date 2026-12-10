import type { ReactNode } from "react";
import { cn } from "cn";

/** Scrollable page body used by the fleet views. */
export function PageFrame({
  children,
  width = "default",
}: {
  children: ReactNode;
  width?: "default" | "wide";
}) {
  return (
    <main className="scroll-thin min-h-0 flex-1 overflow-y-auto">
      <div
        className={cn(
          "mx-auto flex w-full animate-rise flex-col gap-6 px-4 py-8 sm:px-8 sm:py-10",
          width === "wide" ? "max-w-5xl" : "max-w-4xl",
        )}
      >
        {children}
      </div>
    </main>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex max-w-2xl flex-col gap-2">
        <h1 className="text-[clamp(1.75rem,1.3rem+1.5vw,2.4rem)] leading-[1.08] font-semibold tracking-[-0.025em]">
          {title}
        </h1>
        <p className="text-[15px] leading-relaxed text-muted-foreground">{description}</p>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}

/** Friendly empty / signed-out state card. */
export function EmptyState({
  icon,
  title,
  children,
  action,
}: {
  icon: ReactNode;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-2xl border border-border bg-card px-6 py-12 text-center shadow-(--card-shadow)">
      <span className="flex size-11 items-center justify-center rounded-full bg-secondary text-foreground">
        {icon}
      </span>
      <p className="font-heading text-lg font-semibold tracking-tight text-foreground">{title}</p>
      <p className="max-w-sm text-sm leading-relaxed text-muted-foreground">{children}</p>
      {action && <div className="pt-1">{action}</div>}
    </div>
  );
}
