"use client";

import type { ReactNode } from "react";
import { AlertCircle, Info, type LucideIcon } from "lucide-react";

type BadgeTone = "success" | "destructive" | "accent" | "neutral";
type BannerTone = "destructive" | "neutral";
type MetricTone = "neutral" | "success" | "destructive" | "accent";

const BADGE_CLASSES: Record<BadgeTone, string> = {
  success: "bg-success-soft text-success border-success/20",
  destructive: "bg-destructive-soft text-destructive border-destructive/20",
  accent: "bg-accent-soft text-accent border-accent/20",
  neutral: "bg-surface-elevated text-muted-foreground border-border",
};

export function StatusBadge({
  tone = "neutral",
  dot = false,
  children,
}: {
  tone?: BadgeTone;
  dot?: boolean;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 font-mono text-xs font-medium ${BADGE_CLASSES[tone]}`}
    >
      {dot && <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

export function AlertBanner({
  tone = "destructive",
  children,
}: {
  tone?: BannerTone;
  children: ReactNode;
}) {
  const isDestructive = tone === "destructive";
  const Icon = isDestructive ? AlertCircle : Info;
  const containerClass = isDestructive
    ? "border-destructive/30 bg-destructive-soft text-destructive"
    : "border-border bg-surface-elevated text-muted-foreground";

  return (
    <div
      role={isDestructive ? "alert" : "status"}
      className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm ${containerClass}`}
    >
      <Icon aria-hidden="true" className="mt-0.5 h-4 w-4 shrink-0" />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

const METRIC_VALUE_CLASSES: Record<MetricTone, string> = {
  neutral: "text-foreground",
  success: "text-success",
  destructive: "text-destructive",
  accent: "text-accent",
};

const METRIC_ICON_CLASSES: Record<MetricTone, string> = {
  neutral: "bg-surface-elevated text-muted-foreground",
  success: "bg-success-soft text-success",
  destructive: "bg-destructive-soft text-destructive",
  accent: "bg-accent-soft text-accent",
};

export function MetricCard({
  label,
  value,
  icon: Icon,
  tone = "neutral",
}: {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: MetricTone;
}) {
  return (
    <div className="rounded-2xl border border-border bg-glass-surface p-4 shadow-xs backdrop-blur-sm">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{label}</p>
        <span
          className={`inline-flex h-7 w-7 items-center justify-center rounded-lg ${METRIC_ICON_CLASSES[tone]}`}
        >
          <Icon aria-hidden="true" className="h-4 w-4" />
        </span>
      </div>
      <p
        className={`mt-3 font-mono text-2xl font-semibold tabular-nums tracking-tight ${METRIC_VALUE_CLASSES[tone]}`}
      >
        {value}
      </p>
    </div>
  );
}
