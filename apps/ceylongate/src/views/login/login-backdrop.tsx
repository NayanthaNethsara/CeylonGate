import type { CSSProperties } from "react";
import sigiriyaBackdrop from "@/assets/sigiriya-login-backdrop.jpg";
import { cn } from "@/lib/utils";

export interface LoginBackdropProps {
  /** Horizontal pivot for the background image (`object-position` X). */
  pivotX?: string;
  /** Vertical pivot for the background image (`object-position` Y). */
  pivotY?: string;
  className?: string;
}

/**
 * Full-bleed decorative background for the sign-in screen.
 * Uses muted saturation and softened highlights so the artwork sits
 * calmly behind the UI, with radial/edge blending into `bg-background`.
 */
export function LoginBackdrop({ pivotX = "left", pivotY = "62%", className }: LoginBackdropProps) {
  const backdropVars = {
    "--backdrop-pivot-x": pivotX,
    "--backdrop-pivot-y": pivotY,
  } as CSSProperties;

  return (
    <div
      aria-hidden="true"
      style={backdropVars}
      className={cn(
        "pointer-events-none fixed inset-0 z-0 overflow-hidden bg-background select-none",
        className,
      )}
    >
      <img
        src={sigiriyaBackdrop}
        alt=""
        width={1024}
        height={576}
        decoding="async"
        fetchPriority="high"
        className={cn(
          "h-full w-full object-cover [image-rendering:high-quality]",
          "brightness-[0.94] contrast-[0.95] saturate-[0.82]",
          "object-[20%_bottom] sm:object-[var(--backdrop-pivot-x)_var(--backdrop-pivot-y)]",
          "[mask-image:linear-gradient(to_bottom,transparent_0%,black_8%,black_100%)]",
        )}
      />
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_48%_65%_at_78%_42%,var(--background)_0%,transparent_100%)]" />
    </div>
  );
}
