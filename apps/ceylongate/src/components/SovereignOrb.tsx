"use client";

type OrbSize = "sm" | "md" | "lg";

const SIZE_CLASSES: Record<OrbSize, string> = {
  sm: "h-8 w-8",
  md: "h-14 w-14",
  lg: "h-20 w-20",
};

export function SovereignOrb({
  size = "md",
  active = false,
  ariaLabel,
  className = "",
}: {
  size?: OrbSize;
  active?: boolean;
  ariaLabel?: string;
  className?: string;
}) {
  return (
    <div
      role={ariaLabel ? "img" : undefined}
      aria-label={ariaLabel}
      aria-hidden={ariaLabel ? undefined : true}
      className={`sovereign-orb shrink-0 ${SIZE_CLASSES[size]} ${active ? "sovereign-orb--active" : ""} ${className}`}
    />
  );
}
