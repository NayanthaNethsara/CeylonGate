import type { ReactNode } from "react";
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

const tagTones = {
  primary: "border-primary text-primary",
  problem: "border-destructive text-destructive",
  neutral: "border-muted-foreground text-muted-foreground",
};

export function Tag({
  tone = "primary",
  className,
  children,
}: {
  tone?: keyof typeof tagTones;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        "self-start border-l-2 py-0.5 pl-2 text-[11px] font-semibold tracking-[0.08em] whitespace-nowrap uppercase",
        tagTones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StepIndex({ className, children }: { className?: string; children: ReactNode }) {
  return <span className={cn("font-mono text-[13px] text-primary", className)}>{children}</span>;
}

export function PageIntro({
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
    <div className="flex flex-wrap items-end justify-between gap-4 border-b pb-5">
      <div className="flex max-w-3xl flex-col gap-2">
        <Eyebrow>{eyebrow}</Eyebrow>
        <h1 className="font-heading text-[26px] leading-tight font-semibold tracking-tight sm:text-[32px]">
          {title}
        </h1>
        {description && <p className="text-[17px] font-medium">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function SectionHeading({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <Eyebrow className={cn("block border-b pb-2.5", className)}>{children}</Eyebrow>;
}

export function Row({ className, children }: { className?: string; children: ReactNode }) {
  return (
    <div className={cn("flex flex-wrap justify-between gap-x-3 gap-y-1 border-b py-3", className)}>
      {children}
    </div>
  );
}

export function Note({ className, children }: { className?: string; children: ReactNode }) {
  return <span className={cn("text-xs text-muted-foreground", className)}>{children}</span>;
}
