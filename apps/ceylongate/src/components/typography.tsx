import type { ComponentProps, ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Eyebrow({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <span
      className={cn(
        "text-[11px] font-semibold tracking-[0.08em] text-muted-foreground uppercase",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StepIndex({ className, children }: { className?: string; children: ReactNode }) {
  return <span className={cn("text-xs text-primary tabular-nums", className)}>{children}</span>;
}

export function Note({ className, ...props }: ComponentProps<"p">) {
  return <p className={cn("text-xs text-muted-foreground", className)} {...props} />;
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
      <div className="flex max-w-3xl flex-col gap-2">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="text-xl leading-tight font-semibold tracking-tight sm:text-2xl">{title}</h1>
        {description && <p className="text-sm">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function padIndex(index: number) {
  return String(index + 1).padStart(2, "0");
}
