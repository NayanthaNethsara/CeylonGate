import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Eyebrow({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "text-[11px] font-semibold tracking-[0.06em] text-muted-foreground uppercase",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StepIndex({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "inline-flex min-h-6 min-w-6 items-center justify-center border border-primary/25 bg-primary/10 px-2 font-mono text-[11px] font-semibold text-primary tabular-nums",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function Note({ className, ...props }: ComponentProps<"p">) {
  return (
    <p className={cn("text-xs leading-relaxed text-muted-foreground", className)} {...props} />
  );
}

export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: ReactNode;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex max-w-3xl flex-col gap-1.5">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="text-2xl leading-tight font-semibold tracking-[-0.02em] sm:text-[28px]">
          {title}
        </h1>
        {description && <p className="text-sm text-muted-foreground">{description}</p>}
      </div>
      {action}
    </div>
  );
}
